import os
import time
import shutil
import datetime
import joblib
import numpy as np

# ==========================================
# REGLAGES DE L'AGENT
# ==========================================
# True = affiche seulement les predictions sans deplacer les fichiers (securitaire)
# False = deplace vraiment les fichiers dans les 5 dossiers
MODE_SIMULATION = False

# Dossier a surveiller (par defaut : dossier de test)
# Pour surveiller tes vrais Telechargements plus tard, remplace par :
# DOSSIER_A_SURVEILLER = os.path.expanduser("~\\Downloads")
DOSSIER_A_SURVEILLER = os.path.expanduser("~\\Downloads")

# ==========================================
# 1. CHARGEMENT DU MODELE SAUVEGARDE (joblib)
# ==========================================
print("Chargement du modele IA (Foret Aleatoire)...")
modele = joblib.load("modele_random_forest.sav")
scaler = joblib.load("scaler_standard.sav")
encoder = joblib.load("encoder_extension.sav")

dossiers_cibles = {
    0: "Documents_Travail_Etudes",
    1: "Finances_et_Administratif",
    2: "Medias_et_Captures",
    3: "Projets_et_Code",
    4: "Installateurs_et_Archives"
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

# Memes listes generiques que dans 1_creer_dataset.py
mots_travail = ['rapport', 'notes', 'cours', 'projet', 'guide', 'presentation', 'resume', 'cv', 'memo', 'letter', 'report', 'devoir', 'examen', 'etude', 'document', 'travail', 'essai', 'manuel']
mots_finance = ['facture', 'invoice', 'recu', 'receipt', 'banque', 'taxe', 'paie', 'contrat', 'budget', 'statement', 'impot', 'releve', 'paiement', 'compte']
mots_media   = ['screenshot', 'capture', 'ecran', 'img', 'photo', 'video', 'audio', 'clip', 'image', 'pic', 'wallpaper', 'musique', 'voice', 'film']
mots_setup   = ['setup', 'install', 'installer', 'update', 'patch', 'archive', 'backup', 'win64', 'x64', 'x86', 'temp', 'driver', 'release', 'portable']

# ==========================================
# 2. EXTRACTION DES 12 ATTRIBUTS D'UN FICHIER WINDOWS
# ==========================================
def preparer_fichier(chemin_complet):
    nom_fichier = os.path.basename(chemin_complet)
    nom_sans_ext, ext_avec_point = os.path.splitext(nom_fichier)
    ext = ext_avec_point.lstrip('.').lower()
    nom_min = nettoyer_texte(nom_sans_ext)

    # X1 : Extension encodee (-1 si inconnue, pour ne pas la confondre avec .c)
    if ext in encoder.classes_:
        ext_code = encoder.transform([ext])[0]
    else:
        ext_code = -1

    # X2 : Vraie taille du fichier sur Windows (en KB)
    taille_kb = round(os.path.getsize(chemin_complet) / 1024.0, 2)

    # X3 a X6 : Caracteristiques du nom
    name_length = len(nom_sans_ext)
    nb_chiffres = sum(c.isdigit() for c in nom_sans_ext)
    digit_ratio = round(nb_chiffres / max(name_length, 1), 3)
    special_char_cnt = sum(c in '_-()[] .' for c in nom_sans_ext)
    has_code_syntax = 1 if (' ' not in nom_sans_ext and ('_' in nom_sans_ext or any(c.isupper() for c in nom_sans_ext[1:]))) else 0

    # X7 et X8 : Vraie heure et jour du fichier sur Windows
    date_modif = datetime.datetime.fromtimestamp(os.path.getmtime(chemin_complet))
    creation_hour = date_modif.hour
    is_weekend = 1 if date_modif.weekday() >= 5 else 0

    # X9 a X12 : Scores de mots-cles
    def calc_score(liste_mots):
        trouves = sum(1 for mot in liste_mots if mot in nom_min)
        if trouves == 0:
            return 0.10
        elif trouves == 1:
            return 0.70
        else:
            return 0.90

    X_fichier = np.array([[
        ext_code,
        taille_kb,
        name_length,
        digit_ratio,
        special_char_cnt,
        has_code_syntax,
        creation_hour,
        is_weekend,
        calc_score(mots_travail),
        calc_score(mots_finance),
        calc_score(mots_media),
        calc_score(mots_setup)
    ]])

    return scaler.transform(X_fichier)

# ==========================================
# 3. BOUCLE DE SURVEILLANCE EN ARRIERE-PLAN
# ==========================================
os.makedirs(DOSSIER_A_SURVEILLER, exist_ok=True)

print(f"\nAgent actif ! Surveillance du dossier : {DOSSIER_A_SURVEILLER}")
print(f"Mode simulation : {'OUI (aucun fichier deplace)' if MODE_SIMULATION else 'NON (deplacement reel actif)'}")
print("Appuie sur Ctrl + C pour arreter l'agent.\n")

fichiers_deja_vus = set()

try:
    while True:
        for element in os.listdir(DOSSIER_A_SURVEILLER):
            chemin_complet = os.path.join(DOSSIER_A_SURVEILLER, element)

            if os.path.isdir(chemin_complet):
                continue
            if element.endswith(('.crdownload', '.tmp', '.part', '.ini')):
                continue
            if element in fichiers_deja_vus:
                continue

            X_scaled = preparer_fichier(chemin_complet)
            classe_predite = modele.predict(X_scaled)[0]
            confiance = max(modele.predict_proba(X_scaled)[0]) * 100
            nom_dossier = dossiers_cibles[classe_predite]

            if confiance < 35.0:
                print(f"[INCERTAIN - IGNORE] {element} (confiance trop faible : {confiance:.1f}%)")
                fichiers_deja_vus.add(element)
                continue

            if MODE_SIMULATION:
                print(f"[SIMULATION] {element}  --->  {nom_dossier} (confiance : {confiance:.1f}%)")
                fichiers_deja_vus.add(element)
            else:
                dossier_dest = os.path.join(DOSSIER_A_SURVEILLER, nom_dossier)
                os.makedirs(dossier_dest, exist_ok=True)
                chemin_dest = os.path.join(dossier_dest, element)

                if os.path.exists(chemin_dest):
                    base, ext = os.path.splitext(element)
                    chemin_dest = os.path.join(dossier_dest, f"{base}_{int(time.time())}{ext}")

                shutil.move(chemin_complet, chemin_dest)
                print(f"[DEPLACE] {element}  --->  {nom_dossier}/ (confiance : {confiance:.1f}%)")

        time.sleep(5)

except KeyboardInterrupt:
    print("\nAgent arrete proprement.")