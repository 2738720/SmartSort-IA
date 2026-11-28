import os
import re
import sys
import json
import time
import socket
import shutil
import datetime
import threading
import numpy as np
import customtkinter as ctk
from tkinter import filedialog, messagebox
import pystray
from PIL import Image, ImageDraw

# ==========================================
# INSTANCE UNIQUE (EMPECHE LES DOUBLONS)
# ==========================================
IPC_PORT = 47832


def verifier_instance_unique():
    """Tente de reserver un port local. Si deja pris, reveille l'app existante et quitte."""
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        srv.bind(("127.0.0.1", IPC_PORT))
        srv.listen(1)
        return srv
    except OSError:
        # Une instance tourne deja : on lui envoie le signal d'afficher sa fenetre
        try:
            cli = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            cli.settimeout(1.0)
            cli.connect(("127.0.0.1", IPC_PORT))
            cli.sendall(b"SHOW")
            cli.close()
        except Exception:
            pass
        sys.exit(0)


# ==========================================
# CHEMINS & CONSTANTES
# ==========================================
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

CONFIG_FILE = os.path.join(BASE_DIR, "config_agent.json")
HISTO_FILE = os.path.join(BASE_DIR, "historique_tri.json")
ICON_FILE = os.path.join(BASE_DIR, "app_icon.ico")

DOSSIERS_CIBLES = {
    0: "Documents_Travail_Etudes",
    1: "Finances_et_Administratif",
    2: "Medias_et_Captures",
    3: "Projets_et_Code",
    4: "Installateurs_et_Archives"
}

NOMS_COURTS = [
    "Documents & Études",
    "Finances & Administratif",
    "Médias & Captures",
    "Projets & Code",
    "Installateurs & Archives"
]

FREQUENCES_PRESETS = {
    "30 secondes": 30,
    "1 minute": 60,
    "5 minutes": 300,
    "15 minutes": 900,
    "30 minutes": 1800,
    "1 heure": 3600,
    "6 heures": 21600,
    "1 fois par jour": 86400,
    "1 fois par semaine": 604800,
    "Personnalisé...": None
}

UNITES_MULTIPLICATEURS = {
    "Secondes": 1,
    "Minutes": 60,
    "Heures": 3600,
    "Jours": 86400
}

MOTS_TRAVAIL = ['rapport', 'notes', 'cours', 'projet', 'guide', 'presentation', 'resume', 'cv', 'memo', 'letter', 'report', 'devoir', 'examen', 'etude', 'document', 'travail', 'essai', 'manuel']
MOTS_FINANCE = ['facture', 'invoice', 'recu', 'receipt', 'banque', 'taxe', 'paie', 'contrat', 'budget', 'statement', 'impot', 'releve', 'paiement', 'compte']
MOTS_MEDIA   = ['screenshot', 'capture', 'ecran', 'img', 'photo', 'video', 'audio', 'clip', 'image', 'pic', 'wallpaper', 'musique', 'voice', 'film']
MOTS_SETUP   = ['setup', 'install', 'installer', 'update', 'patch', 'archive', 'backup', 'win64', 'x64', 'x86', 'temp', 'driver', 'release', 'portable']

MOTS_VIDES = {
    'de', 'du', 'des', 'le', 'la', 'les', 'un', 'une', 'et', 'en', 'au', 'aux',
    'pour', 'par', 'sur', 'avec', 'dans', 'the', 'and', 'for', 'of', 'to', 'in',
    'copie', 'copy', 'final', 'new', 'nouveau', 'file', 'fichier'
}

COLORS = {
    "bg":          ("#F3F4F6", "#0F1117"),
    "sidebar":     ("#FFFFFF", "#151821"),
    "card":        ("#FFFFFF", "#1B1F2B"),
    "card_alt":    ("#F9FAFB", "#141720"),
    "border":      ("#E5E7EB", "#262C3D"),
    "text":        ("#111827", "#F3F4F6"),
    "text_muted":  ("#6B7280", "#9CA3AF"),
    "accent":      ("#2563EB", "#3B82F6"),
    "accent_hov":  ("#1D4ED8", "#2563EB"),
    "btn_sec":     ("#F3F4F6", "#23293A"),
    "btn_sec_hov": ("#E5E7EB", "#2E364C"),
    "success":     ("#15803D", "#22C55E"),
    "success_bg":  ("#DCFCE7", "#143322"),
    "warning":     ("#B45309", "#F59E0B"),
    "warning_bg":  ("#FEF3C7", "#332614"),
    "danger":      ("#DC2626", "#EF4444"),
    "danger_hov":  ("#B91C1C", "#DC2626"),
    "nav_active":  ("#EFF6FF", "#232B3E"),
}


def nettoyer_texte(texte):
    texte = texte.lower()
    remplacements = [
        ('é', 'e'), ('è', 'e'), ('ê', 'e'), ('ë', 'e'),
        ('à', 'a'), ('â', 'a'), ('î', 'i'), ('ï', 'i'),
        ('ô', 'o'), ('ù', 'u'), ('û', 'u'), ('ç', 'c')
    ]
    for ancien, nouveau in remplacements:
        texte = texte.replace(ancien, nouveau)
    return texte


class SmartSortApp(ctk.CTk):
    def __init__(self, ipc_socket):
        super().__init__()

        self.ipc_socket = ipc_socket
        self.config_data = self.charger_config()
        ctk.set_appearance_mode(self.config_data.get("theme", "Dark"))
        ctk.set_default_color_theme("blue")

        self.title("SmartSort IA")
        self.geometry("1120x700")
        self.minsize(960, 620)
        self.configure(fg_color=COLORS["bg"])

        if os.path.exists(ICON_FILE):
            try:
                self.iconbitmap(ICON_FILE)
            except Exception:
                pass

        # Etat
        self.surveillance_active = False
        self.stop_event = threading.Event()
        self.thread_surveillance = None
        self.fichiers_deja_vus = set()
        self.tray_icon = None
        self.historique = self.charger_historique()

        self.nb_analyses = 0
        self.nb_deplaces = 0
        self.nb_ignores = 0

        # Variables Tkinter
        self.dossier_var = ctk.StringVar(value=self.config_data["dossier"])
        self.mode_ia_var = ctk.StringVar(value=self.config_data.get("mode_ia", "Supervisé"))
        self.sim_var = ctk.BooleanVar(value=self.config_data.get("simulation", True))
        self.reduire_fermeture_var = ctk.BooleanVar(
            value=self.config_data.get("reduire_fermeture", True)
        )
        self.freq_preset_var = ctk.StringVar(
            value=self.config_data.get("freq_preset", "5 minutes")
        )
        self.custom_val_var = ctk.StringVar(
            value=str(self.config_data.get("freq_custom_val", 10))
        )
        self.custom_unit_var = ctk.StringVar(
            value=self.config_data.get("freq_custom_unit", "Minutes")
        )
        self.cat_vars = {
            i: ctk.BooleanVar(value=self.config_data["categories_actives"].get(str(i), True))
            for i in range(5)
        }

        # Modeles IA (charges en arriere-plan pour ouverture instantanee)
        self.modele = None
        self.scaler = None
        self.encoder = None
        self.modeles_prets = False

        # Interface
        self.pages = {}
        self.nav_buttons = {}
        self.construire_interface()
        self.afficher_page("dashboard")
        self.maj_bouton_reverse()
        self.protocol("WM_DELETE_WINDOW", self.fermer_application)

        # Lancer l'ecouteur d'instance unique + chargement IA en arriere-plan
        threading.Thread(target=self.ecouter_ipc, daemon=True).start()
        threading.Thread(target=self.charger_modeles_async, daemon=True).start()

    # ==========================================
    # ECOUTEUR INSTANCE UNIQUE
    # ==========================================
    def ecouter_ipc(self):
        while True:
            try:
                conn, _ = self.ipc_socket.accept()
                data = conn.recv(64)
                conn.close()
                if data == b"SHOW":
                    self.after(0, self.restaurer_fenetre)
            except Exception:
                break

    # ==========================================
    # CONFIG, HISTORIQUE & MODELES ASYNC
    # ==========================================
    def charger_config(self):
        downloads_dir = os.path.join(os.path.expanduser("~"), "Downloads")
        defaut = {
            "dossier": downloads_dir,
            "mode_ia": "Supervisé",
            "nb_auto_dossiers": "Auto",
            "simulation": True,
            "reduire_fermeture": True,
            "seuil_confiance": 35,
            "freq_preset": "5 minutes",
            "freq_custom_val": 10,
            "freq_custom_unit": "Minutes",
            "theme": "Dark",
            "categories_actives": {str(i): True for i in range(5)}
        }
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    defaut.update(data)
            except Exception:
                pass
        if defaut.get("freq_preset") not in FREQUENCES_PRESETS:
            defaut["freq_preset"] = "5 minutes"
        return defaut

    def sauvegarder_config(self):
        self.config_data["dossier"] = self.dossier_var.get()
        self.config_data["mode_ia"] = self.mode_ia_var.get()
        self.config_data["nb_auto_dossiers"] = self.nb_clusters_menu.get()
        self.config_data["simulation"] = self.sim_var.get()
        self.config_data["reduire_fermeture"] = self.reduire_fermeture_var.get()
        self.config_data["seuil_confiance"] = int(self.seuil_slider.get())
        self.config_data["freq_preset"] = self.freq_preset_var.get()
        try:
            val_custom = max(1, int(self.custom_val_var.get()))
        except ValueError:
            val_custom = 10
        self.config_data["freq_custom_val"] = val_custom
        self.config_data["freq_custom_unit"] = self.custom_unit_var.get()
        self.config_data["theme"] = self.theme_menu.get()
        self.config_data["categories_actives"] = {
            str(i): bool(var.get()) for i, var in self.cat_vars.items()
        }
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self.config_data, f, indent=2)
        except Exception:
            pass

    def obtenir_intervalle_secondes(self):
        preset = self.freq_preset_var.get()
        sec = FREQUENCES_PRESETS.get(preset)
        if sec is not None:
            return sec
        try:
            val = max(1, int(self.custom_val_var.get()))
        except ValueError:
            val = 10
        mult = UNITES_MULTIPLICATEURS.get(self.custom_unit_var.get(), 60)
        return max(5, val * mult)  # Minimum 5 secondes pour proteger le CPU

    def formater_frequence(self):
        preset = self.freq_preset_var.get()
        if preset != "Personnalisé...":
            return preset
        try:
            val = max(1, int(self.custom_val_var.get()))
        except ValueError:
            val = 10
        return f"Tous les {val} {self.custom_unit_var.get().lower()}"

    def charger_historique(self):
        if os.path.exists(HISTO_FILE):
            try:
                with open(HISTO_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if "deplacements" in data and "dossiers_crees" in data:
                        return data
            except Exception:
                pass
        return {"deplacements": [], "dossiers_crees": []}

    def sauvegarder_historique(self):
        try:
            with open(HISTO_FILE, "w", encoding="utf-8") as f:
                json.dump(self.historique, f, indent=2)
        except Exception:
            pass

    def charger_modeles_async(self):
        try:
            import joblib
            self.modele = joblib.load(os.path.join(BASE_DIR, "modele_random_forest.sav"))
            self.scaler = joblib.load(os.path.join(BASE_DIR, "scaler_standard.sav"))
            self.encoder = joblib.load(os.path.join(BASE_DIR, "encoder_extension.sav"))
            self.modeles_prets = True
            self.ajouter_log("Modèle IA chargé et prêt.")
        except Exception as e:
            self.ajouter_log(f"[ERREUR] Modèles introuvables dans {BASE_DIR} : {e}")
            self.after(0, lambda: messagebox.showerror(
                "Modèles introuvables",
                f"Impossible de charger les fichiers .sav dans :\n{BASE_DIR}\n\nDétail : {e}"
            ))

    # ==========================================
    # STRUCTURE PRINCIPALE (RAIL + PAGES)
    # ==========================================
    def construire_interface(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # --- BARRE DE NAVIGATION GAUCHE ---
        self.nav_rail = ctk.CTkFrame(
            self, width=220, corner_radius=0,
            fg_color=COLORS["sidebar"], border_width=0
        )
        self.nav_rail.grid(row=0, column=0, sticky="nsew")
        self.nav_rail.grid_propagate(False)
        self.nav_rail.grid_rowconfigure(6, weight=1)

        brand_frame = ctk.CTkFrame(self.nav_rail, fg_color="transparent")
        brand_frame.grid(row=0, column=0, padx=20, pady=(24, 24), sticky="ew")

        ctk.CTkLabel(
            brand_frame, text="SmartSort",
            font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
            text_color=COLORS["text"]
        ).pack(anchor="w")

        ctk.CTkLabel(
            brand_frame, text="Agent de tri local",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=COLORS["text_muted"]
        ).pack(anchor="w")

        nav_items = [
            ("dashboard", "Tableau de bord"),
            ("ia_modes",  "Moteur IA & Modes"),
            ("settings",  "Paramètres"),
        ]
        for idx, (key, label) in enumerate(nav_items, start=1):
            btn = ctk.CTkButton(
                self.nav_rail, text=f"  {label}", height=40, anchor="w",
                corner_radius=8, fg_color="transparent",
                hover_color=COLORS["btn_sec"],
                text_color=COLORS["text_muted"],
                font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
                command=lambda k=key: self.afficher_page(k)
            )
            btn.grid(row=idx, column=0, padx=14, pady=3, sticky="ew")
            self.nav_buttons[key] = btn

        footer = ctk.CTkFrame(
            self.nav_rail, fg_color=COLORS["card_alt"],
            corner_radius=10, border_width=1, border_color=COLORS["border"]
        )
        footer.grid(row=7, column=0, padx=14, pady=18, sticky="ew")

        self.sidebar_status = ctk.CTkLabel(
            footer, text="● En pause",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color=COLORS["warning"]
        )
        self.sidebar_status.pack(anchor="w", padx=12, pady=(10, 2))

        self.sidebar_mode_lbl = ctk.CTkLabel(
            footer, text=f"Mode : {self.mode_ia_var.get()}",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=COLORS["text_muted"]
        )
        self.sidebar_mode_lbl.pack(anchor="w", padx=12, pady=(0, 2))

        self.sidebar_freq_lbl = ctk.CTkLabel(
            footer, text=f"Cycle : {self.formater_frequence()}",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=COLORS["text_muted"]
        )
        self.sidebar_freq_lbl.pack(anchor="w", padx=12, pady=(0, 10))

        # --- CONTENEUR DE PAGES ---
        self.container = ctk.CTkFrame(self, fg_color="transparent")
        self.container.grid(row=0, column=1, sticky="nsew", padx=28, pady=24)
        self.container.grid_columnconfigure(0, weight=1)
        self.container.grid_rowconfigure(0, weight=1)

        self.construire_page_dashboard()
        self.construire_page_ia()
        self.construire_page_settings()

    def afficher_page(self, nom_page):
        for key, frame in self.pages.items():
            if key == nom_page:
                frame.grid(row=0, column=0, sticky="nsew")
                self.nav_buttons[key].configure(
                    fg_color=COLORS["nav_active"],
                    text_color=COLORS["accent"]
                )
            else:
                frame.grid_forget()
                self.nav_buttons[key].configure(
                    fg_color="transparent",
                    text_color=COLORS["text_muted"]
                )

    def creer_carte(self, parent):
        return ctk.CTkFrame(
            parent, fg_color=COLORS["card"], corner_radius=12,
            border_width=1, border_color=COLORS["border"]
        )

    # ==========================================
    # PAGE 1 : TABLEAU DE BORD
    # ==========================================
    def construire_page_dashboard(self):
        page = ctk.CTkFrame(self.container, fg_color="transparent")
        page.grid_columnconfigure(0, weight=1)
        page.grid_rowconfigure(3, weight=1)
        self.pages["dashboard"] = page

        header = ctk.CTkFrame(page, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 18))
        header.grid_columnconfigure(0, weight=1)

        title_col = ctk.CTkFrame(header, fg_color="transparent")
        title_col.grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            title_col, text="Tableau de bord",
            font=ctk.CTkFont(family="Segoe UI", size=24, weight="bold"),
            text_color=COLORS["text"]
        ).pack(anchor="w")

        self.dash_subtitle = ctk.CTkLabel(
            title_col, text="",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=COLORS["text_muted"]
        )
        self.dash_subtitle.pack(anchor="w", pady=(2, 0))

        self.mode_pill = ctk.CTkLabel(
            header, text="MODE SIMULATION", corner_radius=14,
            fg_color=COLORS["warning_bg"], text_color=COLORS["warning"],
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            padx=12, pady=4
        )
        self.mode_pill.grid(row=0, column=1, sticky="e")

        action_card = self.creer_carte(page)
        action_card.grid(row=1, column=0, sticky="ew", pady=(0, 16))
        action_card.grid_columnconfigure(0, weight=1)

        path_row = ctk.CTkFrame(action_card, fg_color="transparent")
        path_row.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 12))
        path_row.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            path_row, text="Dossier cible",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color=COLORS["text_muted"]
        ).grid(row=0, column=0, padx=(0, 12))

        ctk.CTkEntry(
            path_row, textvariable=self.dossier_var, height=34,
            fg_color=COLORS["card_alt"], border_color=COLORS["border"],
            text_color=COLORS["text"]
        ).grid(row=0, column=1, sticky="ew", padx=(0, 8))

        ctk.CTkButton(
            path_row, text="Parcourir", width=90, height=34,
            fg_color=COLORS["btn_sec"], hover_color=COLORS["btn_sec_hov"],
            text_color=COLORS["text"], command=self.choisir_dossier
        ).grid(row=0, column=2, padx=(0, 6))

        ctk.CTkButton(
            path_row, text="Ouvrir", width=76, height=34,
            fg_color=COLORS["btn_sec"], hover_color=COLORS["btn_sec_hov"],
            text_color=COLORS["text"], command=self.ouvrir_dossier
        ).grid(row=0, column=3)

        ctk.CTkFrame(action_card, height=1, fg_color=COLORS["border"]).grid(
            row=1, column=0, sticky="ew", padx=18
        )

        btn_row = ctk.CTkFrame(action_card, fg_color="transparent")
        btn_row.grid(row=2, column=0, sticky="ew", padx=18, pady=14)

        self.btn_toggle = ctk.CTkButton(
            btn_row, text="▶  Démarrer la surveillance", height=38, width=210,
            corner_radius=8, fg_color=COLORS["accent"], hover_color=COLORS["accent_hov"],
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self.basculer_surveillance
        )
        self.btn_toggle.pack(side="left", padx=(0, 10))

        self.btn_scan = ctk.CTkButton(
            btn_row, text="Scanner maintenant", height=38, width=160,
            corner_radius=8, fg_color=COLORS["btn_sec"], hover_color=COLORS["btn_sec_hov"],
            text_color=COLORS["text"], border_width=1, border_color=COLORS["border"],
            font=ctk.CTkFont(family="Segoe UI", size=13),
            command=self.scanner_une_fois
        )
        self.btn_scan.pack(side="left", padx=(0, 10))

        self.btn_reverse = ctk.CTkButton(
            btn_row, text="↩  Reverse (0)", height=38, width=145,
            corner_radius=8, fg_color="transparent", hover_color=COLORS["btn_sec"],
            text_color=COLORS["warning"], border_width=1, border_color=COLORS["border"],
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self.reverse_tout
        )
        self.btn_reverse.pack(side="right")

        stats_row = ctk.CTkFrame(page, fg_color="transparent")
        stats_row.grid(row=2, column=0, sticky="ew", pady=(0, 16))
        for col in range(3):
            stats_row.grid_columnconfigure(col, weight=1)

        self.lbl_stat_analyses = self.creer_carte_stat(stats_row, 0, "Analysés", "0", COLORS["text"])
        self.lbl_stat_deplaces = self.creer_carte_stat(stats_row, 1, "Triés", "0", COLORS["success"])
        self.lbl_stat_ignores  = self.creer_carte_stat(stats_row, 2, "Ignorés", "0", COLORS["text_muted"])

        log_card = self.creer_carte(page)
        log_card.grid(row=3, column=0, sticky="nsew")
        log_card.grid_columnconfigure(0, weight=1)
        log_card.grid_rowconfigure(1, weight=1)

        log_top = ctk.CTkFrame(log_card, fg_color="transparent")
        log_top.grid(row=0, column=0, sticky="ew", padx=18, pady=(14, 8))
        log_top.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            log_top, text="Activité récente",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color=COLORS["text"]
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            log_top, text="Effacer", width=75, height=26,
            fg_color="transparent", hover_color=COLORS["btn_sec"],
            text_color=COLORS["text_muted"],
            font=ctk.CTkFont(family="Segoe UI", size=12),
            command=self.effacer_log
        ).grid(row=0, column=1, sticky="e")

        self.log_box = ctk.CTkTextbox(
            log_card, fg_color=COLORS["card_alt"], text_color=COLORS["text"],
            font=ctk.CTkFont(family="Consolas", size=12),
            corner_radius=8, border_width=1, border_color=COLORS["border"],
            wrap="none"
        )
        self.log_box.grid(row=1, column=0, sticky="nsew", padx=18, pady=(0, 16))
        self.log_box.configure(state="disabled")

        self.maj_entete_dashboard()
        self.ajouter_log("Initialisation du modèle IA en arrière-plan...")

    def creer_carte_stat(self, parent, col, titre, valeur, couleur):
        carte = self.creer_carte(parent)
        padx = (0, 8) if col == 0 else ((8, 0) if col == 2 else (8, 8))
        carte.grid(row=0, column=col, sticky="ew", padx=padx)

        ctk.CTkLabel(
            carte, text=titre, text_color=COLORS["text_muted"],
            font=ctk.CTkFont(family="Segoe UI", size=12)
        ).pack(anchor="w", padx=18, pady=(14, 2))

        lbl = ctk.CTkLabel(
            carte, text=valeur, text_color=couleur,
            font=ctk.CTkFont(family="Segoe UI", size=26, weight="bold")
        )
        lbl.pack(anchor="w", padx=18, pady=(0, 14))
        return lbl

    # ==========================================
    # PAGE 2 : MOTEUR IA & MODES
    # ==========================================
    def construire_page_ia(self):
        page = ctk.CTkScrollableFrame(self.container, fg_color="transparent")
        page.grid_columnconfigure(0, weight=1)
        self.pages["ia_modes"] = page

        ctk.CTkLabel(
            page, text="Moteur IA & Modes de tri",
            font=ctk.CTkFont(family="Segoe UI", size=24, weight="bold"),
            text_color=COLORS["text"]
        ).grid(row=0, column=0, sticky="w", pady=(0, 4))

        ctk.CTkLabel(
            page, text="Choisis comment l'intelligence artificielle organise tes dossiers.",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=COLORS["text_muted"]
        ).grid(row=1, column=0, sticky="w", pady=(0, 18))

        mode_card = self.creer_carte(page)
        mode_card.grid(row=2, column=0, sticky="ew", pady=(0, 16))
        mode_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            mode_card, text="Stratégie de classification",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color=COLORS["text"]
        ).grid(row=0, column=0, sticky="w", padx=20, pady=(16, 10))

        self.mode_selector = ctk.CTkSegmentedButton(
            mode_card,
            values=["Supervisé", "Hybride", "Auto-Dossiers"],
            variable=self.mode_ia_var,
            height=38,
            selected_color=COLORS["accent"],
            selected_hover_color=COLORS["accent_hov"],
            unselected_color=COLORS["card_alt"],
            unselected_hover_color=COLORS["btn_sec"],
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self.on_change_mode_ia
        )
        self.mode_selector.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 12))

        self.mode_desc_lbl = ctk.CTkLabel(
            mode_card, text="", justify="left", wraplength=720,
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=COLORS["text_muted"]
        )
        self.mode_desc_lbl.grid(row=2, column=0, sticky="w", padx=20, pady=(0, 16))

        sup_card = self.creer_carte(page)
        sup_card.grid(row=3, column=0, sticky="ew", pady=(0, 16))
        sup_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            sup_card, text="Réglages du modèle entraîné (Supervisé & Hybride)",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color=COLORS["text"]
        ).grid(row=0, column=0, sticky="w", padx=20, pady=(16, 12))

        slider_row = ctk.CTkFrame(sup_card, fg_color="transparent")
        slider_row.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 14))
        slider_row.grid_columnconfigure(0, weight=1)

        self.seuil_label = ctk.CTkLabel(
            slider_row,
            text=f"Seuil de confiance minimal : {self.config_data['seuil_confiance']}%",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color=COLORS["text"]
        )
        self.seuil_label.grid(row=0, column=0, sticky="w", pady=(0, 6))

        self.seuil_slider = ctk.CTkSlider(
            slider_row, from_=0, to=90, number_of_steps=18,
            button_color=COLORS["accent"], progress_color=COLORS["accent"],
            command=self.on_change_seuil
        )
        self.seuil_slider.set(self.config_data["seuil_confiance"])
        self.seuil_slider.grid(row=1, column=0, sticky="ew")

        ctk.CTkLabel(
            sup_card, text="Catégories autorisées",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color=COLORS["text"]
        ).grid(row=2, column=0, sticky="w", padx=20, pady=(4, 8))

        cats_grid = ctk.CTkFrame(sup_card, fg_color="transparent")
        cats_grid.grid(row=3, column=0, sticky="ew", padx=20, pady=(0, 18))
        cats_grid.grid_columnconfigure((0, 1), weight=1)

        for idx, nom in enumerate(NOMS_COURTS):
            r, c = divmod(idx, 2)
            ctk.CTkCheckBox(
                cats_grid, text=nom, variable=self.cat_vars[idx],
                fg_color=COLORS["accent"], hover_color=COLORS["accent_hov"],
                font=ctk.CTkFont(family="Segoe UI", size=13),
                command=self.sauvegarder_config
            ).grid(row=r, column=c, sticky="w", pady=6, padx=(0, 16))

        km_card = self.creer_carte(page)
        km_card.grid(row=4, column=0, sticky="ew", pady=(0, 16))
        km_card.grid_columnconfigure(0, weight=1)

        km_row = ctk.CTkFrame(km_card, fg_color="transparent")
        km_row.grid(row=0, column=0, sticky="ew", padx=20, pady=16)
        km_row.grid_columnconfigure(0, weight=1)

        km_text = ctk.CTkFrame(km_row, fg_color="transparent")
        km_text.grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            km_text, text="Nombre de groupes automatiques (K-Means)",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color=COLORS["text"]
        ).pack(anchor="w")

        ctk.CTkLabel(
            km_text, text="Utilisé en mode Auto-Dossiers et pour les sous-dossiers du mode Hybride.",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=COLORS["text_muted"]
        ).pack(anchor="w", pady=(2, 0))

        self.nb_clusters_menu = ctk.CTkOptionMenu(
            km_row, values=["Auto", "2", "3", "4", "5", "6"], width=120,
            fg_color=COLORS["btn_sec"], button_color=COLORS["btn_sec_hov"],
            text_color=COLORS["text"],
            command=lambda _: self.sauvegarder_config()
        )
        self.nb_clusters_menu.set(self.config_data.get("nb_auto_dossiers", "Auto"))
        self.nb_clusters_menu.grid(row=0, column=1, sticky="e")

        self.maj_description_mode()

    # ==========================================
    # PAGE 3 : PARAMETRES (AVEC FREQUENCES ECO)
    # ==========================================
    def construire_page_settings(self):
        page = ctk.CTkScrollableFrame(self.container, fg_color="transparent")
        page.grid_columnconfigure(0, weight=1)
        self.pages["settings"] = page

        ctk.CTkLabel(
            page, text="Paramètres",
            font=ctk.CTkFont(family="Segoe UI", size=24, weight="bold"),
            text_color=COLORS["text"]
        ).grid(row=0, column=0, sticky="w", pady=(0, 4))

        ctk.CTkLabel(
            page, text="Préférences générales, économie d'énergie et apparence.",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=COLORS["text_muted"]
        ).grid(row=1, column=0, sticky="w", pady=(0, 18))

        # --- CARTE 1 : COMPORTEMENT & SECURITE ---
        gen_card = self.creer_carte(page)
        gen_card.grid(row=2, column=0, sticky="ew", pady=(0, 16))
        gen_card.grid_columnconfigure(0, weight=1)

        # Simulation
        row1 = ctk.CTkFrame(gen_card, fg_color="transparent")
        row1.grid(row=0, column=0, sticky="ew", padx=20, pady=16)
        row1.grid_columnconfigure(0, weight=1)

        t1 = ctk.CTkFrame(row1, fg_color="transparent")
        t1.grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(
            t1, text="Mode simulation (sécuritaire)",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color=COLORS["text"]
        ).pack(anchor="w")
        ctk.CTkLabel(
            t1, text="Affiche les prédictions dans le journal sans déplacer aucun fichier.",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=COLORS["text_muted"]
        ).pack(anchor="w", pady=(2, 0))

        ctk.CTkSwitch(
            row1, text="", variable=self.sim_var,
            progress_color=COLORS["accent"], command=self.on_change_simulation
        ).grid(row=0, column=1, sticky="e")

        ctk.CTkFrame(gen_card, height=1, fg_color=COLORS["border"]).grid(row=1, column=0, sticky="ew", padx=20)

        # Dossier Downloads
        row2 = ctk.CTkFrame(gen_card, fg_color="transparent")
        row2.grid(row=2, column=0, sticky="ew", padx=20, pady=16)
        row2.grid_columnconfigure(0, weight=1)

        t2 = ctk.CTkFrame(row2, fg_color="transparent")
        t2.grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(
            t2, text="Dossier Téléchargements Windows",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color=COLORS["text"]
        ).pack(anchor="w")
        ctk.CTkLabel(
            t2, text="Réinitialise la cible sur ton dossier Téléchargements par défaut.",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=COLORS["text_muted"]
        ).pack(anchor="w", pady=(2, 0))

        ctk.CTkButton(
            row2, text="Sélectionner", width=120, height=34,
            fg_color=COLORS["btn_sec"], hover_color=COLORS["btn_sec_hov"],
            text_color=COLORS["text"], command=self.selectionner_downloads
        ).grid(row=0, column=1, sticky="e")

        ctk.CTkFrame(gen_card, height=1, fg_color=COLORS["border"]).grid(row=3, column=0, sticky="ew", padx=20)

        # Reduire en arriere-plan
        row3 = ctk.CTkFrame(gen_card, fg_color="transparent")
        row3.grid(row=4, column=0, sticky="ew", padx=20, pady=16)
        row3.grid_columnconfigure(0, weight=1)

        t3 = ctk.CTkFrame(row3, fg_color="transparent")
        t3.grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(
            t3, text="Réduire en arrière-plan à la fermeture",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color=COLORS["text"]
        ).pack(anchor="w")
        ctk.CTkLabel(
            t3, text="Cliquer sur X envoie l'app près de l'horloge Windows sans arrêter la surveillance.",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=COLORS["text_muted"]
        ).pack(anchor="w", pady=(2, 0))

        ctk.CTkSwitch(
            row3, text="", variable=self.reduire_fermeture_var,
            progress_color=COLORS["accent"], command=self.sauvegarder_config
        ).grid(row=0, column=1, sticky="e")

        # --- CARTE 2 : PLANIFICATION & FREQUENCE (ECO BATTERIE) ---
        freq_card = self.creer_carte(page)
        freq_card.grid(row=3, column=0, sticky="ew", pady=(0, 16))
        freq_card.grid_columnconfigure(0, weight=1)

        freq_row = ctk.CTkFrame(freq_card, fg_color="transparent")
        freq_row.grid(row=0, column=0, sticky="ew", padx=20, pady=16)
        freq_row.grid_columnconfigure(0, weight=1)

        tf = ctk.CTkFrame(freq_row, fg_color="transparent")
        tf.grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(
            tf, text="Fréquence de surveillance automatique",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color=COLORS["text"]
        ).pack(anchor="w")
        ctk.CTkLabel(
            tf, text="Des intervalles plus longs économisent le CPU et la batterie (0% CPU en veille).",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=COLORS["text_muted"]
        ).pack(anchor="w", pady=(2, 0))

        self.freq_menu = ctk.CTkOptionMenu(
            freq_row,
            values=list(FREQUENCES_PRESETS.keys()),
            variable=self.freq_preset_var,
            width=180,
            fg_color=COLORS["btn_sec"], button_color=COLORS["btn_sec_hov"],
            text_color=COLORS["text"],
            command=self.on_change_frequence
        )
        self.freq_menu.grid(row=0, column=1, sticky="e")

        # Zone temps personnalise (affichee uniquement si "Personnalise..." est choisi)
        self.custom_freq_frame = ctk.CTkFrame(
            freq_card, fg_color=COLORS["card_alt"], corner_radius=8,
            border_width=1, border_color=COLORS["border"]
        )
        self.custom_freq_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            self.custom_freq_frame, text="Intervalle personnalisé :",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color=COLORS["text"]
        ).grid(row=0, column=0, padx=(14, 10), pady=12, sticky="w")

        ctk.CTkLabel(
            self.custom_freq_frame, text="Chaque",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=COLORS["text_muted"]
        ).grid(row=0, column=2, padx=(0, 6), pady=12)

        self.custom_val_entry = ctk.CTkEntry(
            self.custom_freq_frame, textvariable=self.custom_val_var,
            width=70, height=32, justify="center",
            fg_color=COLORS["card"], border_color=COLORS["border"]
        )
        self.custom_val_entry.grid(row=0, column=3, padx=(0, 8), pady=12)

        self.custom_unit_menu = ctk.CTkOptionMenu(
            self.custom_freq_frame,
            values=list(UNITES_MULTIPLICATEURS.keys()),
            variable=self.custom_unit_var, width=115, height=32,
            fg_color=COLORS["btn_sec"], button_color=COLORS["btn_sec_hov"],
            text_color=COLORS["text"],
            command=lambda _: self.appliquer_frequence_custom()
        )
        self.custom_unit_menu.grid(row=0, column=4, padx=(0, 8), pady=12)

        ctk.CTkButton(
            self.custom_freq_frame, text="Appliquer", width=90, height=32,
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hov"],
            command=self.appliquer_frequence_custom
        ).grid(row=0, column=5, padx=(0, 14), pady=12)

        self.maj_affichage_custom_freq()

        # --- CARTE 3 : APPARENCE ---
        app_card = self.creer_carte(page)
        app_card.grid(row=4, column=0, sticky="ew", pady=(0, 16))
        app_card.grid_columnconfigure(0, weight=1)

        row_theme = ctk.CTkFrame(app_card, fg_color="transparent")
        row_theme.grid(row=0, column=0, sticky="ew", padx=20, pady=16)
        row_theme.grid_columnconfigure(0, weight=1)

        tt = ctk.CTkFrame(row_theme, fg_color="transparent")
        tt.grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(
            tt, text="Thème de l'interface",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color=COLORS["text"]
        ).pack(anchor="w")
        ctk.CTkLabel(
            tt, text="Adapte les couleurs au mode sombre, clair ou au réglage Windows.",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=COLORS["text_muted"]
        ).pack(anchor="w", pady=(2, 0))

        self.theme_menu = ctk.CTkOptionMenu(
            row_theme, values=["Dark", "Light", "System"], width=120,
            fg_color=COLORS["btn_sec"], button_color=COLORS["btn_sec_hov"],
            text_color=COLORS["text"], command=self.changer_theme
        )
        self.theme_menu.set(self.config_data.get("theme", "Dark"))
        self.theme_menu.grid(row=0, column=1, sticky="e")

    # ==========================================
    # MISES A JOUR VISUELLES & ACTIONS
    # ==========================================
    def maj_affichage_custom_freq(self):
        if self.freq_preset_var.get() == "Personnalisé...":
            self.custom_freq_frame.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 16))
        else:
            self.custom_freq_frame.grid_forget()

    def on_change_frequence(self, _=None):
        self.maj_affichage_custom_freq()
        self.sauvegarder_config()
        self.sidebar_freq_lbl.configure(text=f"Cycle : {self.formater_frequence()}")
        self.ajouter_log(f"Fréquence de surveillance -> {self.formater_frequence()}")

    def appliquer_frequence_custom(self):
        try:
            val = int(self.custom_val_var.get())
            if val < 1:
                raise ValueError
        except ValueError:
            self.custom_val_var.set("10")
            messagebox.showwarning("Valeur invalide", "Entre un nombre entier positif (minimum 1).")
            return
        self.sauvegarder_config()
        self.sidebar_freq_lbl.configure(text=f"Cycle : {self.formater_frequence()}")
        self.ajouter_log(f"Fréquence personnalisée appliquée -> {self.formater_frequence()}")

    def maj_description_mode(self):
        mode = self.mode_ia_var.get()
        descriptions = {
            "Supervisé": (
                "Utilise ton modèle Random Forest entraîné pour classer chaque fichier "
                "dans l'une des 5 catégories principales. Idéal pour la surveillance automatique."
            ),
            "Hybride": (
                "Combine les deux approches : Random Forest trie d'abord les fichiers dans les "
                "5 grandes catégories, puis K-Means crée automatiquement des sous-dossiers par sujet "
                "dans chaque catégorie qui contient 3 fichiers ou plus."
            ),
            "Auto-Dossiers": (
                "Apprentissage non supervisé (TF-IDF + K-Means) : l'IA analyse tous les fichiers du dossier "
                "et invente elle-même les groupes et leurs noms sans utiliser de catégories fixes."
            )
        }
        self.mode_desc_lbl.configure(text=descriptions.get(mode, ""))

    def maj_entete_dashboard(self):
        mode = self.mode_ia_var.get()
        self.dash_subtitle.configure(text=f"Moteur actif : {mode}")
        self.sidebar_mode_lbl.configure(text=f"Mode : {mode}")

        if self.sim_var.get():
            self.mode_pill.configure(
                text="MODE SIMULATION", fg_color=COLORS["warning_bg"], text_color=COLORS["warning"]
            )
        else:
            self.mode_pill.configure(
                text="MODE RÉEL ACTIF", fg_color=COLORS["success_bg"], text_color=COLORS["success"]
            )

    def on_change_mode_ia(self, _=None):
        self.fichiers_deja_vus.clear()
        self.maj_description_mode()
        self.maj_entete_dashboard()
        self.sauvegarder_config()
        self.ajouter_log(f"Moteur IA changé -> {self.mode_ia_var.get()}")

    def on_change_simulation(self):
        self.fichiers_deja_vus.clear()
        self.maj_entete_dashboard()
        self.sauvegarder_config()
        etat = "SIMULATION" if self.sim_var.get() else "RÉEL"
        self.ajouter_log(f"Mode de déplacement -> {etat}")

    def on_change_seuil(self, valeur):
        val = int(valeur)
        self.seuil_label.configure(text=f"Seuil de confiance minimal : {val}%")
        self.fichiers_deja_vus.clear()
        self.sauvegarder_config()

    def changer_theme(self, nouveau_theme):
        ctk.set_appearance_mode(nouveau_theme)
        self.sauvegarder_config()

    def choisir_dossier(self):
        dossier = filedialog.askdirectory(initialdir=self.dossier_var.get())
        if dossier:
            self.dossier_var.set(dossier)
            self.fichiers_deja_vus.clear()
            self.sauvegarder_config()
            self.ajouter_log(f"Dossier cible : {dossier}")

    def selectionner_downloads(self):
        dl = os.path.join(os.path.expanduser("~"), "Downloads")
        self.dossier_var.set(dl)
        self.fichiers_deja_vus.clear()
        self.sauvegarder_config()
        self.ajouter_log(f"Dossier défini sur Téléchargements : {dl}")

    def ouvrir_dossier(self):
        dossier = self.dossier_var.get()
        os.makedirs(dossier, exist_ok=True)
        os.startfile(dossier)

    def effacer_log(self):
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")

    def ajouter_log(self, message):
        heure = datetime.datetime.now().strftime("%H:%M:%S")
        ligne = f"[{heure}] {message}\n"

        def _ecrire():
            self.log_box.configure(state="normal")
            self.log_box.insert("end", ligne)
            self.log_box.see("end")
            self.log_box.configure(state="disabled")

        self.after(0, _ecrire)

    def maj_stats(self):
        def _maj():
            self.lbl_stat_analyses.configure(text=str(self.nb_analyses))
            self.lbl_stat_deplaces.configure(text=str(self.nb_deplaces))
            self.lbl_stat_ignores.configure(text=str(self.nb_ignores))
        self.after(0, _maj)

    def maj_bouton_reverse(self):
        nb = len(self.historique["deplacements"])
        self.after(0, lambda: self.btn_reverse.configure(text=f"↩  Reverse ({nb})"))

    # ==========================================
    # DEPLACEMENT & HISTORIQUE PERSISTANT
    # ==========================================
    def deplacer_avec_historique(self, chemin_src, dossier_parent, chemin_relatif_dest):
        parties = [p for p in chemin_relatif_dest.replace("\\", "/").split("/") if p]
        dossier_courant = dossier_parent
        for p in parties:
            dossier_courant = os.path.join(dossier_courant, p)
            if not os.path.exists(dossier_courant):
                os.makedirs(dossier_courant, exist_ok=True)
                if dossier_courant not in self.historique["dossiers_crees"]:
                    self.historique["dossiers_crees"].append(dossier_courant)

        nom_fichier = os.path.basename(chemin_src)
        chemin_dest = os.path.join(dossier_courant, nom_fichier)
        if os.path.exists(chemin_dest):
            base, ext = os.path.splitext(nom_fichier)
            chemin_dest = os.path.join(dossier_courant, f"{base}_{int(time.time())}{ext}")

        shutil.move(chemin_src, chemin_dest)
        self.historique["deplacements"].append({"src": chemin_src, "dst": chemin_dest})
        self.sauvegarder_historique()
        self.maj_bouton_reverse()
        return chemin_dest

    # ==========================================
    # EXTRACTION & CLUSTERING K-MEANS (LAZY IMPORT)
    # ==========================================
    def preparer_fichier(self, chemin_complet):
        nom_fichier = os.path.basename(chemin_complet)
        nom_sans_ext, ext_avec_point = os.path.splitext(nom_fichier)
        ext = ext_avec_point.lstrip('.').lower()
        nom_min = nettoyer_texte(nom_sans_ext)

        ext_code = self.encoder.transform([ext])[0] if ext in self.encoder.classes_ else -1
        taille_kb = round(os.path.getsize(chemin_complet) / 1024.0, 2)
        name_length = len(nom_sans_ext)
        nb_chiffres = sum(c.isdigit() for c in nom_sans_ext)
        digit_ratio = round(nb_chiffres / max(name_length, 1), 3)
        special_char_cnt = sum(c in '_-()[] .' for c in nom_sans_ext)
        has_code_syntax = 1 if (' ' not in nom_sans_ext and ('_' in nom_sans_ext or any(c.isupper() for c in nom_sans_ext[1:]))) else 0

        date_modif = datetime.datetime.fromtimestamp(os.path.getmtime(chemin_complet))
        creation_hour = date_modif.hour
        is_weekend = 1 if date_modif.weekday() >= 5 else 0

        def calc_score(liste_mots):
            trouves = sum(1 for mot in liste_mots if mot in nom_min)
            if trouves == 0:
                return 0.10
            elif trouves == 1:
                return 0.70
            return 0.90

        X_fichier = np.array([[
            ext_code, taille_kb, name_length, digit_ratio,
            special_char_cnt, has_code_syntax, creation_hour, is_weekend,
            calc_score(MOTS_TRAVAIL), calc_score(MOTS_FINANCE),
            calc_score(MOTS_MEDIA), calc_score(MOTS_SETUP)
        ]])
        return self.scaler.transform(X_fichier)

    def grouper_par_kmeans(self, liste_fichiers, k_force=None):
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.cluster import KMeans

        corpus = []
        for f in liste_fichiers:
            nom_sans_ext, ext_pt = os.path.splitext(f)
            ext = ext_pt.lstrip('.').lower()
            mots = re.findall(r'[a-zA-Z]{2,}', nettoyer_texte(nom_sans_ext))
            mots_filtres = [m for m in mots if m not in MOTS_VIDES]
            corpus.append(" ".join(mots_filtres + [ext, ext]))

        if k_force is not None:
            k = max(2, min(k_force, len(liste_fichiers)))
        else:
            choix_k = self.nb_clusters_menu.get()
            if choix_k == "Auto":
                k = max(2, min(6, len(liste_fichiers) // 3))
            else:
                k = max(2, min(int(choix_k), len(liste_fichiers)))

        vect = TfidfVectorizer(min_df=1)
        X_tfidf = vect.fit_transform(corpus)
        km = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = km.fit_predict(X_tfidf)
        termes = np.array(vect.get_feature_names_out())

        noms_clusters = {}
        noms_utilises = set()
        for c in range(k):
            indices = np.where(labels == c)[0]
            moyenne = np.asarray(X_tfidf[indices].mean(axis=0)).ravel()
            top_idx = moyenne.argsort()[::-1][:2]
            top_mots = [termes[i].capitalize() for i in top_idx if moyenne[i] > 0]
            nom_brut = "Auto_" + ("_".join(top_mots) if top_mots else f"Groupe_{c+1}")
            nom_propre = re.sub(r'[^a-zA-Z0-9_-]', '', nom_brut)
            if nom_propre in noms_utilises:
                nom_propre = f"{nom_propre}_{c+1}"
            noms_utilises.add(nom_propre)
            noms_clusters[c] = nom_propre

        return {f: noms_clusters[c] for f, c in zip(liste_fichiers, labels)}

    # ==========================================
    # LES 3 MODES DE TRAITEMENT
    # ==========================================
    def traiter_mode_supervise(self, dossier, fichiers):
        if not self.modeles_prets:
            self.ajouter_log("Patiente 1 seconde : chargement du modèle IA en cours...")
            return
        seuil = int(self.seuil_slider.get())
        mode_sim = self.sim_var.get()

        for element in fichiers:
            if element in self.fichiers_deja_vus:
                continue
            chemin_complet = os.path.join(dossier, element)
            try:
                X_scaled = self.preparer_fichier(chemin_complet)
                classe = int(self.modele.predict(X_scaled)[0])
                confiance = float(max(self.modele.predict_proba(X_scaled)[0]) * 100)
                nom_dossier = DOSSIERS_CIBLES[classe]
                self.nb_analyses += 1

                if not self.cat_vars[classe].get():
                    self.nb_ignores += 1
                    self.fichiers_deja_vus.add(element)
                    self.ajouter_log(f"[IGNORE]     {element} -> catégorie désactivée")
                    self.maj_stats()
                    continue

                if confiance < seuil:
                    self.nb_ignores += 1
                    self.fichiers_deja_vus.add(element)
                    self.ajouter_log(f"[INCERTAIN]  {element} ({confiance:.1f}% < {seuil}%)")
                    self.maj_stats()
                    continue

                if mode_sim:
                    self.fichiers_deja_vus.add(element)
                    self.ajouter_log(f"[SIMULATION] {element}  ->  {nom_dossier}/  ({confiance:.1f}%)")
                else:
                    self.deplacer_avec_historique(chemin_complet, dossier, nom_dossier)
                    self.nb_deplaces += 1
                    self.ajouter_log(f"[DEPLACE]    {element}  ->  {nom_dossier}/  ({confiance:.1f}%)")
                self.maj_stats()
            except Exception as e:
                self.ajouter_log(f"[ERREUR]     {element} : {e}")

    def traiter_mode_hybride(self, dossier, fichiers):
        if not self.modeles_prets:
            self.ajouter_log("Patiente 1 seconde : chargement du modèle IA en cours...")
            return
        a_traiter = [f for f in fichiers if f not in self.fichiers_deja_vus]
        if not a_traiter:
            return

        seuil = int(self.seuil_slider.get())
        mode_sim = self.sim_var.get()
        groupes_rf = {}

        for element in a_traiter:
            chemin_complet = os.path.join(dossier, element)
            try:
                X_scaled = self.preparer_fichier(chemin_complet)
                classe = int(self.modele.predict(X_scaled)[0])
                confiance = float(max(self.modele.predict_proba(X_scaled)[0]) * 100)
                nom_parent = DOSSIERS_CIBLES[classe]
                self.nb_analyses += 1

                if not self.cat_vars[classe].get():
                    self.nb_ignores += 1
                    self.fichiers_deja_vus.add(element)
                    self.ajouter_log(f"[IGNORE]     {element} -> catégorie désactivée")
                    self.maj_stats()
                    continue

                if confiance < seuil:
                    self.nb_ignores += 1
                    self.fichiers_deja_vus.add(element)
                    self.ajouter_log(f"[INCERTAIN]  {element} ({confiance:.1f}% < {seuil}%)")
                    self.maj_stats()
                    continue

                groupes_rf.setdefault(nom_parent, []).append((element, confiance))
            except Exception as e:
                self.ajouter_log(f"[ERREUR]     {element} : {e}")

        for nom_parent, items in groupes_rf.items():
            noms_fichiers = [x[0] for x in items]
            confiances = {x[0]: x[1] for x in items}

            if len(noms_fichiers) >= 3:
                try:
                    choix_k = self.nb_clusters_menu.get()
                    k_sub = max(2, min(4, len(noms_fichiers) // 2)) if choix_k == "Auto" else min(int(choix_k), len(noms_fichiers) - 1)
                    mapping_sub = self.grouper_par_kmeans(noms_fichiers, k_force=k_sub)
                except Exception:
                    mapping_sub = {f: "" for f in noms_fichiers}
            else:
                mapping_sub = {f: "" for f in noms_fichiers}

            for f in noms_fichiers:
                chemin_complet = os.path.join(dossier, f)
                sous_dossier = mapping_sub[f]
                rel_dest = f"{nom_parent}/{sous_dossier}" if sous_dossier else nom_parent
                conf = confiances[f]

                if mode_sim:
                    self.fichiers_deja_vus.add(f)
                    self.ajouter_log(f"[HYBRIDE SIM] {f}  ->  {rel_dest}/  ({conf:.1f}%)")
                else:
                    self.deplacer_avec_historique(chemin_complet, dossier, rel_dest)
                    self.nb_deplaces += 1
                    self.ajouter_log(f"[HYBRIDE]     {f}  ->  {rel_dest}/  ({conf:.1f}%)")
                self.maj_stats()

    def traiter_mode_auto_dossiers(self, dossier, fichiers):
        a_traiter = [f for f in fichiers if f not in self.fichiers_deja_vus]
        if len(a_traiter) < 2:
            if len(a_traiter) == 1:
                self.ajouter_log("[AUTO] Il faut au moins 2 fichiers pour former des groupes automatiques.")
                self.fichiers_deja_vus.add(a_traiter[0])
            return

        mode_sim = self.sim_var.get()
        try:
            mapping = self.grouper_par_kmeans(a_traiter)
            dossiers_uniq = sorted(set(mapping.values()))
            self.ajouter_log(f"[AUTO] Groupes détectés : {', '.join(dossiers_uniq)}")

            for f, nom_dossier in mapping.items():
                chemin_complet = os.path.join(dossier, f)
                self.nb_analyses += 1
                if mode_sim:
                    self.fichiers_deja_vus.add(f)
                    self.ajouter_log(f"[AUTO SIM]   {f}  ->  {nom_dossier}/")
                else:
                    self.deplacer_avec_historique(chemin_complet, dossier, nom_dossier)
                    self.nb_deplaces += 1
                    self.ajouter_log(f"[AUTO]       {f}  ->  {nom_dossier}/")
                self.maj_stats()
        except Exception as e:
            self.ajouter_log(f"[ERREUR AUTO] {e}")

    # ==========================================
    # SURVEILLANCE 0% CPU & REVERSE
    # ==========================================
    def traiter_dossier(self):
        dossier = self.dossier_var.get()
        if not os.path.exists(dossier):
            os.makedirs(dossier, exist_ok=True)
        try:
            elements = os.listdir(dossier)
        except Exception as e:
            self.ajouter_log(f"[ERREUR] Impossible de lire le dossier : {e}")
            return

        fichiers = [
            el for el in elements
            if not os.path.isdir(os.path.join(dossier, el))
            and not el.endswith(('.crdownload', '.tmp', '.part', '.ini'))
        ]
        if not fichiers:
            return

        mode = self.mode_ia_var.get()
        if mode == "Supervisé":
            self.traiter_mode_supervise(dossier, fichiers)
        elif mode == "Hybride":
            self.traiter_mode_hybride(dossier, fichiers)
        else:
            self.traiter_mode_auto_dossiers(dossier, fichiers)

    def scanner_une_fois(self):
        self.fichiers_deja_vus.clear()
        threading.Thread(target=self.traiter_dossier, daemon=True).start()

    def basculer_surveillance(self):
        if not self.surveillance_active:
            self.surveillance_active = True
            self.stop_event.clear()
            self.btn_toggle.configure(
                text="⏹  Arrêter la surveillance",
                fg_color=COLORS["danger"], hover_color=COLORS["danger_hov"]
            )
            self.sidebar_status.configure(text="● Surveillance active", text_color=COLORS["success"])
            self.ajouter_log(f"Surveillance démarrée ({self.formater_frequence()}).")
            self.thread_surveillance = threading.Thread(target=self.boucle_surveillance, daemon=True)
            self.thread_surveillance.start()
        else:
            self.surveillance_active = False
            self.stop_event.set()
            self.btn_toggle.configure(
                text="▶  Démarrer la surveillance",
                fg_color=COLORS["accent"], hover_color=COLORS["accent_hov"]
            )
            self.sidebar_status.configure(text="● En pause", text_color=COLORS["warning"])
            self.ajouter_log("Surveillance arrêtée.")

    def boucle_surveillance(self):
        while self.surveillance_active and not self.stop_event.is_set():
            self.traiter_dossier()
            intervalle_sec = self.obtenir_intervalle_secondes()
            if self.stop_event.wait(timeout=intervalle_sec):
                break

    def reverse_tout(self):
        nb = len(self.historique["deplacements"])
        if nb == 0:
            self.ajouter_log("Aucun déplacement enregistré à restaurer.")
            return

        if not messagebox.askyesno(
            "Confirmer le Reverse",
            f"Remettre les {nb} fichier(s) exactement à leur emplacement d'origine\n"
            f"et supprimer les dossiers vides créés par l'IA ?"
        ):
            return

        if self.surveillance_active:
            self.basculer_surveillance()

        restaures = 0
        restants = []
        for item in reversed(self.historique["deplacements"]):
            src, dst = item["src"], item["dst"]
            if os.path.exists(dst):
                try:
                    os.makedirs(os.path.dirname(src), exist_ok=True)
                    shutil.move(dst, src)
                    restaures += 1
                except Exception as e:
                    self.ajouter_log(f"[ERREUR REVERSE] {os.path.basename(dst)} : {e}")
                    restants.append(item)

        self.historique["deplacements"] = list(reversed(restants))

        dossiers_tries = sorted(self.historique["dossiers_crees"], key=len, reverse=True)
        dossiers_supprimes = 0
        dossiers_restants = []
        for d in dossiers_tries:
            if os.path.exists(d) and os.path.isdir(d):
                try:
                    if not os.listdir(d):
                        os.rmdir(d)
                        dossiers_supprimes += 1
                    else:
                        dossiers_restants.append(d)
                except Exception:
                    dossiers_restants.append(d)

        self.historique["dossiers_crees"] = dossiers_restants
        self.sauvegarder_historique()
        self.maj_bouton_reverse()
        self.fichiers_deja_vus.clear()

        self.ajouter_log(
            f"[REVERSE] {restaures} fichier(s) restauré(s), {dossiers_supprimes} dossier(s) vide(s) supprimé(s)."
        )

    # ==========================================
    # ZONE DE NOTIFICATION WINDOWS (TRAY)
    # ==========================================
    def creer_image_tray(self):
        if os.path.exists(ICON_FILE):
            try:
                return Image.open(ICON_FILE).resize((64, 64), Image.Resampling.LANCZOS)
            except Exception:
                pass
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle((4, 4, 60, 60), radius=14, fill=(37, 99, 235, 255))
        draw.rounded_rectangle((14, 22, 50, 48), radius=4, fill=(255, 255, 255, 255))
        return img

    def cacher_dans_tray(self):
        self.sauvegarder_config()
        self.withdraw()
        if self.tray_icon is None:
            menu = pystray.Menu(
                pystray.MenuItem("Ouvrir SmartSort", self.tray_ouvrir, default=True),
                pystray.MenuItem("Démarrer / Arrêter surveillance", self.tray_basculer),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Quitter complètement", self.tray_quitter)
            )
            self.tray_icon = pystray.Icon(
                "SmartSort IA", self.creer_image_tray(), "SmartSort IA", menu
            )
            self.tray_icon.run_detached()

    def tray_ouvrir(self, icon=None, item=None):
        self.after(0, self.restaurer_fenetre)

    def tray_basculer(self, icon=None, item=None):
        self.after(0, self.basculer_surveillance)

    def tray_quitter(self, icon=None, item=None):
        self.after(0, self.quitter_completement)

    def restaurer_fenetre(self):
        self.deiconify()
        self.state("normal")
        self.lift()
        self.focus_force()

    def fermer_application(self):
        if self.reduire_fermeture_var.get():
            self.cacher_dans_tray()
        else:
            self.quitter_completement()

    def quitter_completement(self):
        self.surveillance_active = False
        self.stop_event.set()
        self.sauvegarder_config()
        if self.tray_icon is not None:
            self.tray_icon.stop()
            self.tray_icon = None
        try:
            self.ipc_socket.close()
        except Exception:
            pass
        self.destroy()


if __name__ == "__main__":
    ipc_sock = verifier_instance_unique()
    app = SmartSortApp(ipc_sock)
    app.mainloop()