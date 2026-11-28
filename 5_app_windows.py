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
from translations import TRANSLATIONS, LANG_LABELS, detecter_langue_windows

# ==========================================
# INSTANCE UNIQUE (EMPECHE LES DOUBLONS)
# ==========================================
IPC_PORT = 47832


def verifier_instance_unique():
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        srv.bind(("127.0.0.1", IPC_PORT))
        srv.listen(1)
        return srv
    except OSError:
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

FREQ_SECONDS = {
    "30s": 30, "1m": 60, "5m": 300, "15m": 900, "30m": 1800,
    "1h": 3600, "6h": 21600, "1d": 86400, "1w": 604800, "custom": None
}
UNIT_MULT = {"sec": 1, "min": 60, "hr": 3600, "day": 86400}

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

        # Etat interne
        self.surveillance_active = False
        self.stop_event = threading.Event()
        self.thread_surveillance = None
        self.fichiers_deja_vus = set()
        self.tray_icon = None
        self.historique = self.charger_historique()
        self.log_buffer = []

        self.nb_analyses = 0
        self.nb_deplaces = 0
        self.nb_ignores = 0

        # Variables liees a la config
        self.dossier_var = ctk.StringVar(value=self.config_data["dossier"])
        self.mode_key = self.config_data["mode_ia"]          # supervised | hybrid | auto
        self.freq_key = self.config_data["freq_preset"]      # 30s, 1m, 5m, ..., custom
        self.unit_key = self.config_data["freq_custom_unit"] # sec | min | hr | day
        self.lang_pref = self.config_data["language"]        # auto | fr | en | es | de | pt | it
        self.theme_key = self.config_data["theme"]           # Dark | Light | System

        self.sim_var = ctk.BooleanVar(value=self.config_data["simulation"])
        self.reduire_fermeture_var = ctk.BooleanVar(value=self.config_data["reduire_fermeture"])
        self.custom_val_var = ctk.StringVar(value=str(self.config_data["freq_custom_val"]))
        self.cat_vars = {
            i: ctk.BooleanVar(value=self.config_data["categories_actives"].get(str(i), True))
            for i in range(5)
        }

        # Modeles IA (charges en arriere-plan)
        self.modele = None
        self.scaler = None
        self.encoder = None
        self.modeles_prets = False

        # Interface
        self.page_actuelle = "dashboard"
        self.pages = {}
        self.nav_buttons = {}
        self.construire_interface()
        self.afficher_page("dashboard")
        self.ajouter_log(self.t("log_init"))
        self.protocol("WM_DELETE_WINDOW", self.fermer_application)

        threading.Thread(target=self.ecouter_ipc, daemon=True).start()
        threading.Thread(target=self.charger_modeles_async, daemon=True).start()

    # ==========================================
    # TRADUCTION (I18N)
    # ==========================================
    def code_langue_actif(self):
        if self.lang_pref == "auto":
            return detecter_langue_windows()
        return self.lang_pref if self.lang_pref in TRANSLATIONS else "en"

    def t(self, key, **kwargs):
        pack = TRANSLATIONS.get(self.code_langue_actif(), TRANSLATIONS["en"])
        val = pack.get(key, TRANSLATIONS["en"].get(key, key))
        if isinstance(val, str) and kwargs:
            return val.format(**kwargs)
        return val

    def libelle_mode(self, key=None):
        k = key or self.mode_key
        return self.t(f"mode_{k}")

    def formater_frequence(self):
        if self.freq_key != "custom":
            return self.t("freqs")[self.freq_key]
        try:
            val = max(1, int(self.custom_val_var.get()))
        except ValueError:
            val = 10
        unit_txt = self.t("units")[self.unit_key].lower()
        return f"{self.t('freq_every')} {val} {unit_txt}"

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
            "mode_ia": "supervised",
            "nb_auto_dossiers": "Auto",
            "simulation": False,          # Desactive par defaut
            "reduire_fermeture": True,
            "seuil_confiance": 35,
            "freq_preset": "5m",
            "freq_custom_val": 10,
            "freq_custom_unit": "min",
            "language": "auto",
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

        # Compatibilite avec anciens fichiers config_agent.json
        migr_mode = {"Supervisé": "supervised", "Hybride": "hybrid", "Auto-Dossiers": "auto"}
        if defaut["mode_ia"] in migr_mode:
            defaut["mode_ia"] = migr_mode[defaut["mode_ia"]]
        if defaut["mode_ia"] not in ("supervised", "hybrid", "auto"):
            defaut["mode_ia"] = "supervised"

        migr_freq = {
            "30 secondes": "30s", "1 minute": "1m", "5 minutes": "5m",
            "15 minutes": "15m", "30 minutes": "30m", "1 heure": "1h",
            "6 heures": "6h", "1 fois par jour": "1d", "1 fois par semaine": "1w",
            "Personnalisé...": "custom"
        }
        if defaut["freq_preset"] in migr_freq:
            defaut["freq_preset"] = migr_freq[defaut["freq_preset"]]
        if defaut["freq_preset"] not in FREQ_SECONDS:
            defaut["freq_preset"] = "5m"

        migr_unit = {"Secondes": "sec", "Minutes": "min", "Heures": "hr", "Jours": "day"}
        if defaut["freq_custom_unit"] in migr_unit:
            defaut["freq_custom_unit"] = migr_unit[defaut["freq_custom_unit"]]
        if defaut["freq_custom_unit"] not in UNIT_MULT:
            defaut["freq_custom_unit"] = "min"

        if defaut["language"] not in LANG_LABELS:
            defaut["language"] = "auto"

        return defaut

    def sauvegarder_config(self):
        self.config_data["dossier"] = self.dossier_var.get()
        self.config_data["mode_ia"] = self.mode_key
        self.config_data["nb_auto_dossiers"] = self.nb_clusters_menu.get()
        self.config_data["simulation"] = self.sim_var.get()
        self.config_data["reduire_fermeture"] = self.reduire_fermeture_var.get()
        self.config_data["seuil_confiance"] = int(self.seuil_slider.get())
        self.config_data["freq_preset"] = self.freq_key
        try:
            val_custom = max(1, int(self.custom_val_var.get()))
        except ValueError:
            val_custom = 10
        self.config_data["freq_custom_val"] = val_custom
        self.config_data["freq_custom_unit"] = self.unit_key
        self.config_data["language"] = self.lang_pref
        self.config_data["theme"] = self.theme_key
        self.config_data["categories_actives"] = {
            str(i): bool(var.get()) for i, var in self.cat_vars.items()
        }
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self.config_data, f, indent=2)
        except Exception:
            pass

    def obtenir_intervalle_secondes(self):
        sec = FREQ_SECONDS.get(self.freq_key)
        if sec is not None:
            return sec
        try:
            val = max(1, int(self.custom_val_var.get()))
        except ValueError:
            val = 10
        return max(5, val * UNIT_MULT.get(self.unit_key, 60))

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
            self.ajouter_log(self.t("log_ready"))
        except Exception as e:
            self.ajouter_log(f"[ERROR] {e}")
            self.after(0, lambda: messagebox.showerror(
                self.t("dlg_models_title"),
                self.t("dlg_models_msg", path=BASE_DIR, err=e)
            ))

    # ==========================================
    # STRUCTURE PRINCIPALE (RECONSTRUCTIBLE POUR LANGUE EN DIRECT)
    # ==========================================
    def reconstruire_interface(self):
        page_courante = self.page_actuelle
        for widget in self.winfo_children():
            widget.destroy()
        self.pages = {}
        self.nav_buttons = {}
        self.construire_interface()
        self.afficher_page(page_courante)
        # Reafficher l'historique du journal
        self.log_box.configure(state="normal")
        for ligne in self.log_buffer:
            self.log_box.insert("end", ligne)
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def construire_interface(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # --- BARRE DE NAVIGATION GAUCHE ---
        self.nav_rail = ctk.CTkFrame(
            self, width=225, corner_radius=0,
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
            brand_frame, text=self.t("brand_sub"),
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=COLORS["text_muted"]
        ).pack(anchor="w")

        nav_items = [
            ("dashboard", self.t("nav_dashboard")),
            ("ia_modes",  self.t("nav_ia")),
            ("settings",  self.t("nav_settings")),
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

        stat_txt = self.t("status_active") if self.surveillance_active else self.t("status_paused")
        stat_col = COLORS["success"] if self.surveillance_active else COLORS["warning"]
        self.sidebar_status = ctk.CTkLabel(
            footer, text=stat_txt,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color=stat_col
        )
        self.sidebar_status.pack(anchor="w", padx=12, pady=(10, 2))

        self.sidebar_mode_lbl = ctk.CTkLabel(
            footer, text=self.t("sidebar_mode", mode=self.libelle_mode()),
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=COLORS["text_muted"]
        )
        self.sidebar_mode_lbl.pack(anchor="w", padx=12, pady=(0, 2))

        self.sidebar_freq_lbl = ctk.CTkLabel(
            footer, text=self.t("sidebar_cycle", freq=self.formater_frequence()),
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
        self.page_actuelle = nom_page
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
            title_col, text=self.t("dash_title"),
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
            header, text="", corner_radius=14,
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
            path_row, text=self.t("target_folder"),
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color=COLORS["text_muted"]
        ).grid(row=0, column=0, padx=(0, 12))

        ctk.CTkEntry(
            path_row, textvariable=self.dossier_var, height=34,
            fg_color=COLORS["card_alt"], border_color=COLORS["border"],
            text_color=COLORS["text"]
        ).grid(row=0, column=1, sticky="ew", padx=(0, 8))

        ctk.CTkButton(
            path_row, text=self.t("btn_browse"), width=95, height=34,
            fg_color=COLORS["btn_sec"], hover_color=COLORS["btn_sec_hov"],
            text_color=COLORS["text"], command=self.choisir_dossier
        ).grid(row=0, column=2, padx=(0, 6))

        ctk.CTkButton(
            path_row, text=self.t("btn_open"), width=76, height=34,
            fg_color=COLORS["btn_sec"], hover_color=COLORS["btn_sec_hov"],
            text_color=COLORS["text"], command=self.ouvrir_dossier
        ).grid(row=0, column=3)

        ctk.CTkFrame(action_card, height=1, fg_color=COLORS["border"]).grid(
            row=1, column=0, sticky="ew", padx=18
        )

        btn_row = ctk.CTkFrame(action_card, fg_color="transparent")
        btn_row.grid(row=2, column=0, sticky="ew", padx=18, pady=14)

        btn_txt = self.t("btn_stop") if self.surveillance_active else self.t("btn_start")
        btn_fg = COLORS["danger"] if self.surveillance_active else COLORS["accent"]
        btn_hov = COLORS["danger_hov"] if self.surveillance_active else COLORS["accent_hov"]
        self.btn_toggle = ctk.CTkButton(
            btn_row, text=btn_txt, height=38, width=215,
            corner_radius=8, fg_color=btn_fg, hover_color=btn_hov,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self.basculer_surveillance
        )
        self.btn_toggle.pack(side="left", padx=(0, 10))

        self.btn_scan = ctk.CTkButton(
            btn_row, text=self.t("btn_scan"), height=38, width=160,
            corner_radius=8, fg_color=COLORS["btn_sec"], hover_color=COLORS["btn_sec_hov"],
            text_color=COLORS["text"], border_width=1, border_color=COLORS["border"],
            font=ctk.CTkFont(family="Segoe UI", size=13),
            command=self.scanner_une_fois
        )
        self.btn_scan.pack(side="left", padx=(0, 10))

        nb_rev = len(self.historique["deplacements"])
        self.btn_reverse = ctk.CTkButton(
            btn_row, text=self.t("btn_reverse", n=nb_rev), height=38, width=155,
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

        self.lbl_stat_analyses = self.creer_carte_stat(stats_row, 0, self.t("stat_analyzed"), str(self.nb_analyses), COLORS["text"])
        self.lbl_stat_deplaces = self.creer_carte_stat(stats_row, 1, self.t("stat_sorted"), str(self.nb_deplaces), COLORS["success"])
        self.lbl_stat_ignores  = self.creer_carte_stat(stats_row, 2, self.t("stat_ignored"), str(self.nb_ignores), COLORS["text_muted"])

        log_card = self.creer_carte(page)
        log_card.grid(row=3, column=0, sticky="nsew")
        log_card.grid_columnconfigure(0, weight=1)
        log_card.grid_rowconfigure(1, weight=1)

        log_top = ctk.CTkFrame(log_card, fg_color="transparent")
        log_top.grid(row=0, column=0, sticky="ew", padx=18, pady=(14, 8))
        log_top.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            log_top, text=self.t("log_title"),
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color=COLORS["text"]
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            log_top, text=self.t("btn_clear"), width=75, height=26,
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
            page, text=self.t("ia_title"),
            font=ctk.CTkFont(family="Segoe UI", size=24, weight="bold"),
            text_color=COLORS["text"]
        ).grid(row=0, column=0, sticky="w", pady=(0, 4))

        ctk.CTkLabel(
            page, text=self.t("ia_sub"),
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=COLORS["text_muted"]
        ).grid(row=1, column=0, sticky="w", pady=(0, 18))

        mode_card = self.creer_carte(page)
        mode_card.grid(row=2, column=0, sticky="ew", pady=(0, 16))
        mode_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            mode_card, text=self.t("ia_strategy"),
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color=COLORS["text"]
        ).grid(row=0, column=0, sticky="w", padx=20, pady=(16, 10))

        self.mode_labels_map = {
            self.t("mode_supervised"): "supervised",
            self.t("mode_hybrid"): "hybrid",
            self.t("mode_auto"): "auto",
        }
        self.mode_selector = ctk.CTkSegmentedButton(
            mode_card,
            values=list(self.mode_labels_map.keys()),
            height=38,
            selected_color=COLORS["accent"],
            selected_hover_color=COLORS["accent_hov"],
            unselected_color=COLORS["card_alt"],
            unselected_hover_color=COLORS["btn_sec"],
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self.on_change_mode_ia
        )
        self.mode_selector.set(self.libelle_mode())
        self.mode_selector.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 12))

        self.mode_desc_lbl = ctk.CTkLabel(
            mode_card, text=self.t(f"desc_{self.mode_key}"), justify="left", wraplength=720,
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=COLORS["text_muted"]
        )
        self.mode_desc_lbl.grid(row=2, column=0, sticky="w", padx=20, pady=(0, 16))

        sup_card = self.creer_carte(page)
        sup_card.grid(row=3, column=0, sticky="ew", pady=(0, 16))
        sup_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            sup_card, text=self.t("sup_settings"),
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color=COLORS["text"]
        ).grid(row=0, column=0, sticky="w", padx=20, pady=(16, 12))

        slider_row = ctk.CTkFrame(sup_card, fg_color="transparent")
        slider_row.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 14))
        slider_row.grid_columnconfigure(0, weight=1)

        self.seuil_label = ctk.CTkLabel(
            slider_row,
            text=self.t("conf_label", val=self.config_data["seuil_confiance"]),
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
            sup_card, text=self.t("allowed_cats"),
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color=COLORS["text"]
        ).grid(row=2, column=0, sticky="w", padx=20, pady=(4, 8))

        cats_grid = ctk.CTkFrame(sup_card, fg_color="transparent")
        cats_grid.grid(row=3, column=0, sticky="ew", padx=20, pady=(0, 18))
        cats_grid.grid_columnconfigure((0, 1), weight=1)

        for idx, nom in enumerate(self.t("cats")):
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
            km_text, text=self.t("km_title"),
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color=COLORS["text"]
        ).pack(anchor="w")

        ctk.CTkLabel(
            km_text, text=self.t("km_sub"),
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

    # ==========================================
    # PAGE 3 : PARAMETRES (LANGUE, FREQUENCE, THEME)
    # ==========================================
    def construire_page_settings(self):
        page = ctk.CTkScrollableFrame(self.container, fg_color="transparent")
        page.grid_columnconfigure(0, weight=1)
        self.pages["settings"] = page

        ctk.CTkLabel(
            page, text=self.t("set_title"),
            font=ctk.CTkFont(family="Segoe UI", size=24, weight="bold"),
            text_color=COLORS["text"]
        ).grid(row=0, column=0, sticky="w", pady=(0, 4))

        ctk.CTkLabel(
            page, text=self.t("set_sub"),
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
        ctk.CTkLabel(t1, text=self.t("sim_title"), font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"), text_color=COLORS["text"]).pack(anchor="w")
        ctk.CTkLabel(t1, text=self.t("sim_sub"), font=ctk.CTkFont(family="Segoe UI", size=12), text_color=COLORS["text_muted"]).pack(anchor="w", pady=(2, 0))
        ctk.CTkSwitch(row1, text="", variable=self.sim_var, progress_color=COLORS["accent"], command=self.on_change_simulation).grid(row=0, column=1, sticky="e")

        ctk.CTkFrame(gen_card, height=1, fg_color=COLORS["border"]).grid(row=1, column=0, sticky="ew", padx=20)

        # Downloads
        row2 = ctk.CTkFrame(gen_card, fg_color="transparent")
        row2.grid(row=2, column=0, sticky="ew", padx=20, pady=16)
        row2.grid_columnconfigure(0, weight=1)
        t2 = ctk.CTkFrame(row2, fg_color="transparent")
        t2.grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(t2, text=self.t("dl_title"), font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"), text_color=COLORS["text"]).pack(anchor="w")
        ctk.CTkLabel(t2, text=self.t("dl_sub"), font=ctk.CTkFont(family="Segoe UI", size=12), text_color=COLORS["text_muted"]).pack(anchor="w", pady=(2, 0))
        ctk.CTkButton(row2, text=self.t("btn_select"), width=120, height=34, fg_color=COLORS["btn_sec"], hover_color=COLORS["btn_sec_hov"], text_color=COLORS["text"], command=self.selectionner_downloads).grid(row=0, column=1, sticky="e")

        ctk.CTkFrame(gen_card, height=1, fg_color=COLORS["border"]).grid(row=3, column=0, sticky="ew", padx=20)

        # Tray
        row3 = ctk.CTkFrame(gen_card, fg_color="transparent")
        row3.grid(row=4, column=0, sticky="ew", padx=20, pady=16)
        row3.grid_columnconfigure(0, weight=1)
        t3 = ctk.CTkFrame(row3, fg_color="transparent")
        t3.grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(t3, text=self.t("tray_opt_title"), font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"), text_color=COLORS["text"]).pack(anchor="w")
        ctk.CTkLabel(t3, text=self.t("tray_opt_sub"), font=ctk.CTkFont(family="Segoe UI", size=12), text_color=COLORS["text_muted"]).pack(anchor="w", pady=(2, 0))
        ctk.CTkSwitch(row3, text="", variable=self.reduire_fermeture_var, progress_color=COLORS["accent"], command=self.sauvegarder_config).grid(row=0, column=1, sticky="e")

        # --- CARTE 2 : FREQUENCE ---
        freq_card = self.creer_carte(page)
        freq_card.grid(row=3, column=0, sticky="ew", pady=(0, 16))
        freq_card.grid_columnconfigure(0, weight=1)

        freq_row = ctk.CTkFrame(freq_card, fg_color="transparent")
        freq_row.grid(row=0, column=0, sticky="ew", padx=20, pady=16)
        freq_row.grid_columnconfigure(0, weight=1)
        tf = ctk.CTkFrame(freq_row, fg_color="transparent")
        tf.grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(tf, text=self.t("freq_title"), font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"), text_color=COLORS["text"]).pack(anchor="w")
        ctk.CTkLabel(tf, text=self.t("freq_sub"), font=ctk.CTkFont(family="Segoe UI", size=12), text_color=COLORS["text_muted"]).pack(anchor="w", pady=(2, 0))

        freqs_dict = self.t("freqs")
        self.freq_label_to_key = {v: k for k, v in freqs_dict.items()}
        self.freq_menu = ctk.CTkOptionMenu(
            freq_row, values=list(freqs_dict.values()), width=185,
            fg_color=COLORS["btn_sec"], button_color=COLORS["btn_sec_hov"],
            text_color=COLORS["text"], command=self.on_change_frequence
        )
        self.freq_menu.set(freqs_dict[self.freq_key])
        self.freq_menu.grid(row=0, column=1, sticky="e")

        self.custom_freq_frame = ctk.CTkFrame(
            freq_card, fg_color=COLORS["card_alt"], corner_radius=8,
            border_width=1, border_color=COLORS["border"]
        )
        self.custom_freq_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(self.custom_freq_frame, text=self.t("freq_custom_lbl"), font=ctk.CTkFont(family="Segoe UI", size=13), text_color=COLORS["text"]).grid(row=0, column=0, padx=(14, 10), pady=12, sticky="w")
        ctk.CTkLabel(self.custom_freq_frame, text=self.t("freq_every"), font=ctk.CTkFont(family="Segoe UI", size=12), text_color=COLORS["text_muted"]).grid(row=0, column=2, padx=(0, 6), pady=12)

        self.custom_val_entry = ctk.CTkEntry(
            self.custom_freq_frame, textvariable=self.custom_val_var,
            width=70, height=32, justify="center",
            fg_color=COLORS["card"], border_color=COLORS["border"]
        )
        self.custom_val_entry.grid(row=0, column=3, padx=(0, 8), pady=12)

        units_dict = self.t("units")
        self.unit_label_to_key = {v: k for k, v in units_dict.items()}
        self.custom_unit_menu = ctk.CTkOptionMenu(
            self.custom_freq_frame, values=list(units_dict.values()), width=120, height=32,
            fg_color=COLORS["btn_sec"], button_color=COLORS["btn_sec_hov"],
            text_color=COLORS["text"], command=self.on_change_unit
        )
        self.custom_unit_menu.set(units_dict[self.unit_key])
        self.custom_unit_menu.grid(row=0, column=4, padx=(0, 8), pady=12)

        ctk.CTkButton(
            self.custom_freq_frame, text=self.t("btn_apply"), width=90, height=32,
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hov"],
            command=self.appliquer_frequence_custom
        ).grid(row=0, column=5, padx=(0, 14), pady=12)

        self.maj_affichage_custom_freq()

        # --- CARTE 3 : LANGUE & APPARENCE ---
        app_card = self.creer_carte(page)
        app_card.grid(row=4, column=0, sticky="ew", pady=(0, 16))
        app_card.grid_columnconfigure(0, weight=1)

        # Langue
        row_lang = ctk.CTkFrame(app_card, fg_color="transparent")
        row_lang.grid(row=0, column=0, sticky="ew", padx=20, pady=16)
        row_lang.grid_columnconfigure(0, weight=1)
        tl = ctk.CTkFrame(row_lang, fg_color="transparent")
        tl.grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(tl, text=self.t("lang_title"), font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"), text_color=COLORS["text"]).pack(anchor="w")
        ctk.CTkLabel(tl, text=self.t("lang_sub"), font=ctk.CTkFont(family="Segoe UI", size=12), text_color=COLORS["text_muted"]).pack(anchor="w", pady=(2, 0))

        self.lang_label_to_key = {v: k for k, v in LANG_LABELS.items()}
        self.lang_menu = ctk.CTkOptionMenu(
            row_lang, values=list(LANG_LABELS.values()), width=160,
            fg_color=COLORS["btn_sec"], button_color=COLORS["btn_sec_hov"],
            text_color=COLORS["text"], command=self.changer_langue
        )
        self.lang_menu.set(LANG_LABELS[self.lang_pref])
        self.lang_menu.grid(row=0, column=1, sticky="e")

        ctk.CTkFrame(app_card, height=1, fg_color=COLORS["border"]).grid(row=1, column=0, sticky="ew", padx=20)

        # Theme
        row_theme = ctk.CTkFrame(app_card, fg_color="transparent")
        row_theme.grid(row=2, column=0, sticky="ew", padx=20, pady=16)
        row_theme.grid_columnconfigure(0, weight=1)
        tt = ctk.CTkFrame(row_theme, fg_color="transparent")
        tt.grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(tt, text=self.t("theme_title"), font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"), text_color=COLORS["text"]).pack(anchor="w")
        ctk.CTkLabel(tt, text=self.t("theme_sub"), font=ctk.CTkFont(family="Segoe UI", size=12), text_color=COLORS["text_muted"]).pack(anchor="w", pady=(2, 0))

        themes_dict = self.t("themes")
        self.theme_label_to_key = {v: k for k, v in themes_dict.items()}
        self.theme_menu = ctk.CTkOptionMenu(
            row_theme, values=list(themes_dict.values()), width=160,
            fg_color=COLORS["btn_sec"], button_color=COLORS["btn_sec_hov"],
            text_color=COLORS["text"], command=self.changer_theme
        )
        self.theme_menu.set(themes_dict[self.theme_key])
        self.theme_menu.grid(row=0, column=1, sticky="e")

    # ==========================================
    # ACTIONS & MISES A JOUR VISUELLES
    # ==========================================
    def maj_affichage_custom_freq(self):
        if self.freq_key == "custom":
            self.custom_freq_frame.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 16))
        else:
            self.custom_freq_frame.grid_forget()

    def on_change_frequence(self, label_choisi):
        self.freq_key = self.freq_label_to_key[label_choisi]
        self.maj_affichage_custom_freq()
        self.sauvegarder_config()
        self.sidebar_freq_lbl.configure(text=self.t("sidebar_cycle", freq=self.formater_frequence()))

    def on_change_unit(self, label_choisi):
        self.unit_key = self.unit_label_to_key[label_choisi]
        self.appliquer_frequence_custom()

    def appliquer_frequence_custom(self):
        try:
            val = int(self.custom_val_var.get())
            if val < 1:
                raise ValueError
        except ValueError:
            self.custom_val_var.set("10")
            messagebox.showwarning(self.t("dlg_invalid_title"), self.t("dlg_invalid_msg"))
            return
        self.sauvegarder_config()
        self.sidebar_freq_lbl.configure(text=self.t("sidebar_cycle", freq=self.formater_frequence()))

    def changer_langue(self, label_choisi):
        self.lang_pref = self.lang_label_to_key[label_choisi]
        self.sauvegarder_config()
        self.reconstruire_interface()

    def changer_theme(self, label_choisi):
        self.theme_key = self.theme_label_to_key[label_choisi]
        ctk.set_appearance_mode(self.theme_key)
        self.sauvegarder_config()

    def maj_entete_dashboard(self):
        mode_lbl = self.libelle_mode()
        self.dash_subtitle.configure(text=self.t("dash_sub", mode=mode_lbl))
        self.sidebar_mode_lbl.configure(text=self.t("sidebar_mode", mode=mode_lbl))
        if self.sim_var.get():
            self.mode_pill.configure(text=self.t("pill_sim"), fg_color=COLORS["warning_bg"], text_color=COLORS["warning"])
        else:
            self.mode_pill.configure(text=self.t("pill_real"), fg_color=COLORS["success_bg"], text_color=COLORS["success"])

    def on_change_mode_ia(self, label_choisi):
        self.mode_key = self.mode_labels_map[label_choisi]
        self.fichiers_deja_vus.clear()
        self.mode_desc_lbl.configure(text=self.t(f"desc_{self.mode_key}"))
        self.maj_entete_dashboard()
        self.sauvegarder_config()

    def on_change_simulation(self):
        self.fichiers_deja_vus.clear()
        self.maj_entete_dashboard()
        self.sauvegarder_config()

    def on_change_seuil(self, valeur):
        val = int(valeur)
        self.seuil_label.configure(text=self.t("conf_label", val=val))
        self.fichiers_deja_vus.clear()
        self.sauvegarder_config()

    def choisir_dossier(self):
        dossier = filedialog.askdirectory(initialdir=self.dossier_var.get())
        if dossier:
            self.dossier_var.set(dossier)
            self.fichiers_deja_vus.clear()
            self.sauvegarder_config()

    def selectionner_downloads(self):
        dl = os.path.join(os.path.expanduser("~"), "Downloads")
        self.dossier_var.set(dl)
        self.fichiers_deja_vus.clear()
        self.sauvegarder_config()

    def ouvrir_dossier(self):
        dossier = self.dossier_var.get()
        os.makedirs(dossier, exist_ok=True)
        os.startfile(dossier)

    def effacer_log(self):
        self.log_buffer.clear()
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")

    def ajouter_log(self, message):
        heure = datetime.datetime.now().strftime("%H:%M:%S")
        ligne = f"[{heure}] {message}\n"
        self.log_buffer.append(ligne)
        if len(self.log_buffer) > 300:
            self.log_buffer = self.log_buffer[-300:]

        def _ecrire():
            try:
                self.log_box.configure(state="normal")
                self.log_box.insert("end", ligne)
                self.log_box.see("end")
                self.log_box.configure(state="disabled")
            except Exception:
                pass

        self.after(0, _ecrire)

    def maj_stats(self):
        def _maj():
            try:
                self.lbl_stat_analyses.configure(text=str(self.nb_analyses))
                self.lbl_stat_deplaces.configure(text=str(self.nb_deplaces))
                self.lbl_stat_ignores.configure(text=str(self.nb_ignores))
            except Exception:
                pass
        self.after(0, _maj)

    def maj_bouton_reverse(self):
        nb = len(self.historique["deplacements"])
        self.after(0, lambda: self.btn_reverse.configure(text=self.t("btn_reverse", n=nb)))

    # ==========================================
    # DEPLACEMENT, IA & CLUSTERING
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
            return 0.10 if trouves == 0 else (0.70 if trouves == 1 else 0.90)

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
            k = max(2, min(6, len(liste_fichiers) // 3)) if choix_k == "Auto" else max(2, min(int(choix_k), len(liste_fichiers)))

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
            nom_brut = "Auto_" + ("_".join(top_mots) if top_mots else f"Group_{c+1}")
            nom_propre = re.sub(r'[^a-zA-Z0-9_-]', '', nom_brut)
            if nom_propre in noms_utilises:
                nom_propre = f"{nom_propre}_{c+1}"
            noms_utilises.add(nom_propre)
            noms_clusters[c] = nom_propre

        return {f: noms_clusters[c] for f, c in zip(liste_fichiers, labels)}

    def traiter_mode_supervise(self, dossier, fichiers):
        if not self.modeles_prets:
            self.ajouter_log(self.t("log_wait"))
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

                if not self.cat_vars[classe].get() or confiance < seuil:
                    self.nb_ignores += 1
                    self.fichiers_deja_vus.add(element)
                    self.ajouter_log(f"[SKIP]  {element} ({confiance:.1f}%)")
                    self.maj_stats()
                    continue

                if mode_sim:
                    self.fichiers_deja_vus.add(element)
                    self.ajouter_log(f"[SIM]   {element}  ->  {nom_dossier}/  ({confiance:.1f}%)")
                else:
                    self.deplacer_avec_historique(chemin_complet, dossier, nom_dossier)
                    self.nb_deplaces += 1
                    self.ajouter_log(f"[MOVED] {element}  ->  {nom_dossier}/  ({confiance:.1f}%)")
                self.maj_stats()
            except Exception as e:
                self.ajouter_log(f"[ERROR] {element}: {e}")

    def traiter_mode_hybride(self, dossier, fichiers):
        if not self.modeles_prets:
            self.ajouter_log(self.t("log_wait"))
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

                if not self.cat_vars[classe].get() or confiance < seuil:
                    self.nb_ignores += 1
                    self.fichiers_deja_vus.add(element)
                    self.ajouter_log(f"[SKIP]  {element} ({confiance:.1f}%)")
                    self.maj_stats()
                    continue

                groupes_rf.setdefault(nom_parent, []).append((element, confiance))
            except Exception as e:
                self.ajouter_log(f"[ERROR] {element}: {e}")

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
                    self.ajouter_log(f"[HYBRID SIM] {f}  ->  {rel_dest}/  ({conf:.1f}%)")
                else:
                    self.deplacer_avec_historique(chemin_complet, dossier, rel_dest)
                    self.nb_deplaces += 1
                    self.ajouter_log(f"[HYBRID]     {f}  ->  {rel_dest}/  ({conf:.1f}%)")
                self.maj_stats()

    def traiter_mode_auto_dossiers(self, dossier, fichiers):
        a_traiter = [f for f in fichiers if f not in self.fichiers_deja_vus]
        if len(a_traiter) < 2:
            if len(a_traiter) == 1:
                self.ajouter_log(self.t("log_need_2"))
                self.fichiers_deja_vus.add(a_traiter[0])
            return

        mode_sim = self.sim_var.get()
        try:
            mapping = self.grouper_par_kmeans(a_traiter)
            self.ajouter_log(self.t("log_groups", g=", ".join(sorted(set(mapping.values())))))
            for f, nom_dossier in mapping.items():
                chemin_complet = os.path.join(dossier, f)
                self.nb_analyses += 1
                if mode_sim:
                    self.fichiers_deja_vus.add(f)
                    self.ajouter_log(f"[AUTO SIM] {f}  ->  {nom_dossier}/")
                else:
                    self.deplacer_avec_historique(chemin_complet, dossier, nom_dossier)
                    self.nb_deplaces += 1
                    self.ajouter_log(f"[AUTO]     {f}  ->  {nom_dossier}/")
                self.maj_stats()
        except Exception as e:
            self.ajouter_log(f"[ERROR AUTO] {e}")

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
            self.ajouter_log(f"[ERROR] {e}")
            return

        fichiers = [
            el for el in elements
            if not os.path.isdir(os.path.join(dossier, el))
            and not el.endswith(('.crdownload', '.tmp', '.part', '.ini'))
        ]
        if not fichiers:
            return

        if self.mode_key == "supervised":
            self.traiter_mode_supervise(dossier, fichiers)
        elif self.mode_key == "hybrid":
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
            self.btn_toggle.configure(text=self.t("btn_stop"), fg_color=COLORS["danger"], hover_color=COLORS["danger_hov"])
            self.sidebar_status.configure(text=self.t("status_active"), text_color=COLORS["success"])
            self.ajouter_log(self.t("log_started", freq=self.formater_frequence()))
            self.thread_surveillance = threading.Thread(target=self.boucle_surveillance, daemon=True)
            self.thread_surveillance.start()
        else:
            self.surveillance_active = False
            self.stop_event.set()
            self.btn_toggle.configure(text=self.t("btn_start"), fg_color=COLORS["accent"], hover_color=COLORS["accent_hov"])
            self.sidebar_status.configure(text=self.t("status_paused"), text_color=COLORS["warning"])
            self.ajouter_log(self.t("log_stopped"))

    def boucle_surveillance(self):
        while self.surveillance_active and not self.stop_event.is_set():
            self.traiter_dossier()
            if self.stop_event.wait(timeout=self.obtenir_intervalle_secondes()):
                break

    def reverse_tout(self):
        nb = len(self.historique["deplacements"])
        if nb == 0:
            self.ajouter_log(self.t("log_no_rev"))
            return

        if not messagebox.askyesno(self.t("dlg_rev_title"), self.t("dlg_rev_msg", n=nb)):
            return

        if self.surveillance_active:
            self.basculer_surveillance()

        restaures, restants = 0, []
        for item in reversed(self.historique["deplacements"]):
            src, dst = item["src"], item["dst"]
            if os.path.exists(dst):
                try:
                    os.makedirs(os.path.dirname(src), exist_ok=True)
                    shutil.move(dst, src)
                    restaures += 1
                except Exception as e:
                    self.ajouter_log(f"[ERROR REVERSE] {os.path.basename(dst)}: {e}")
                    restants.append(item)

        self.historique["deplacements"] = list(reversed(restants))

        dossiers_supprimes, dossiers_restants = 0, []
        for d in sorted(self.historique["dossiers_crees"], key=len, reverse=True):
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
        self.ajouter_log(self.t("log_rev_done", f=restaures, d=dossiers_supprimes))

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
        return img

    def cacher_dans_tray(self):
        self.sauvegarder_config()
        self.withdraw()
        if self.tray_icon is None:
            menu = pystray.Menu(
                pystray.MenuItem(lambda _: self.t("tray_open"), self.tray_ouvrir, default=True),
                pystray.MenuItem(lambda _: self.t("tray_toggle"), self.tray_basculer),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(lambda _: self.t("tray_quit"), self.tray_quitter)
            )
            self.tray_icon = pystray.Icon("SmartSort IA", self.creer_image_tray(), "SmartSort IA", menu)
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