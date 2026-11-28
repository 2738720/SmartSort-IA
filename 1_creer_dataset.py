import os
import random
import numpy as np
import pandas as pd

np.random.seed(42)
random.seed(42)

# Enleve les accents pour que "Présentation" corresponde a "presentation"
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

# Listes de mots-cles 100% generiques (valables pour n'importe quel utilisateur)
mots_travail = ['rapport', 'notes', 'cours', 'projet', 'guide', 'presentation', 'resume', 'cv', 'memo', 'letter', 'report', 'devoir', 'examen', 'etude', 'document', 'travail', 'essai', 'manuel']
mots_finance = ['facture', 'invoice', 'recu', 'receipt', 'banque', 'taxe', 'paie', 'contrat', 'budget', 'statement', 'impot', 'releve', 'paiement', 'compte']
mots_media   = ['screenshot', 'capture', 'ecran', 'img', 'photo', 'video', 'audio', 'clip', 'image', 'pic', 'wallpaper', 'musique', 'voice', 'film']
mots_setup   = ['setup', 'install', 'installer', 'update', 'patch', 'archive', 'backup', 'win64', 'x64', 'x86', 'temp', 'driver', 'release', 'portable']

noms_vagues = ['document', 'scan', 'fichier', 'download', 'export', 'untitled', 'nouveau', 'file', 'copie', 'piece_jointe']

def extraire_colonnes_nom(nom_fichier):
    nom_sans_ext = os.path.splitext(nom_fichier)[0]
    nom_min = nettoyer_texte(nom_sans_ext)

    name_length = len(nom_sans_ext)
    nb_chiffres = sum(c.isdigit() for c in nom_sans_ext)
    digit_ratio = round(nb_chiffres / max(name_length, 1), 3)
    special_char_cnt = sum(c in '_-()[] .' for c in nom_sans_ext)
    has_code_syntax = 1 if (' ' not in nom_sans_ext and ('_' in nom_sans_ext or any(c.isupper() for c in nom_sans_ext[1:]))) else 0

    def calc_score(liste_mots):
        trouves = sum(1 for mot in liste_mots if mot in nom_min)
        if trouves == 0:
            return round(np.random.uniform(0.0, 0.15), 2)
        elif trouves == 1:
            return round(np.random.uniform(0.55, 0.85), 2)
        else:
            return round(np.random.uniform(0.80, 1.0), 2)

    return (
        name_length, digit_ratio, special_char_cnt, has_code_syntax,
        calc_score(mots_travail), calc_score(mots_finance),
        calc_score(mots_media), calc_score(mots_setup)
    )

# --- CHARGEMENT DES SOURCES KAGGLE ---
fichiers_s1_travail = []
fichiers_s1_finance = []

if os.path.exists("docs-sm"):
    print("Source 1 (Kaggle docs-sm) trouvee !")
    for dossier in ['presentation', 'resume', 'scientific_report', 'scientific_publication', 'memo', 'letter']:
        chemin = os.path.join("docs-sm", dossier)
        if os.path.exists(chemin):
            for f in os.listdir(chemin):
                fichiers_s1_travail.append((os.path.splitext(f)[0], dossier))
    for dossier in ['invoice', 'budget', 'form']:
        chemin = os.path.join("docs-sm", dossier)
        if os.path.exists(chemin):
            for f in os.listdir(chemin):
                fichiers_s1_finance.append((os.path.splitext(f)[0], dossier))
    random.shuffle(fichiers_s1_travail)
    random.shuffle(fichiers_s1_finance)

noms_s2_code = []
if os.path.exists("github_dataset.csv"):
    print("Source 2 (Kaggle github_dataset.csv) trouvee !")
    df_git = pd.read_csv("github_dataset.csv")
    col_repo = df_git.columns[0]
    for repo in df_git[col_repo].dropna().head(600):
        noms_s2_code.append(str(repo).split('/')[-1].replace('-', '_'))
    random.shuffle(noms_s2_code)

# --- GENERATION DES 3 000 LIGNES (600 PAR CLASSE) ---
lignes = []
suffixes_augmentation = ['', '', '', ' (1)', '_copie', '_final', '_v2', '_2026']

for classe in range(5):
    for i in range(600):
        est_vague = random.random() < 0.25

        if classe == 0:  # Documents_Travail_Etudes
            ext = random.choices(['pdf', 'docx', 'pptx', 'txt'], weights=[45, 30, 15, 10])[0]
            # 50% noms generiques sans longs chiffres + 50% noms issus de Kaggle docs-sm
            if i < 300 or i >= len(fichiers_s1_travail):
                if est_vague:
                    base = random.choice(['Document_Travail', 'Texte_Final', 'Brouillon', 'Page_Titre', 'Feuille_Route', 'Article'])
                else:
                    base = random.choice(['Rapport_Annuel', 'Notes_Cours', 'Presentation_Equipe', 'Guide_Utilisateur', 'CV_Professionnel', 'Devoir_Histoire', 'Examen_Pratique', 'Manuel_Reference', 'Essai_Projet'])
            else:
                nom_brut, dossier = fichiers_s1_travail[i]
                base = nom_brut if est_vague else (dossier + "_" + nom_brut)

            # Tailles realistes par extension (.docx/.txt souvent plus legers que .pdf/.pptx)
            if ext in ['docx', 'txt']:
                taille = np.random.lognormal(mean=4.0, sigma=1.0)   # ~15 KB a 400 KB
            else:
                taille = np.random.lognormal(mean=6.2, sigma=1.5)   # ~50 KB a 15 000 KB
            heure = int(np.clip(np.random.normal(14, 4), 8, 22))
            weekend = random.choices([0, 1], weights=[75, 25])[0]

        elif classe == 1:  # Finances_et_Administratif
            ext = random.choices(['pdf', 'xlsx', 'csv', 'png'], weights=[55, 20, 10, 15])[0]
            if i < 250 or i >= len(fichiers_s1_finance):
                base = (random.choice(noms_vagues) if est_vague else random.choice(['Facture_Client', 'Recu_Achat', 'Invoice_Service', 'Releve_Banque', 'Budget_Mensuel', 'Contrat_Location', 'Declaration_Impot'])) + f"_{random.randint(202401, 202612)}"
            else:
                nom_brut, dossier = fichiers_s1_finance[i]
                base = nom_brut if est_vague else (dossier + "_" + nom_brut)
            taille = np.random.lognormal(mean=4.8, sigma=0.9)       # ~30 KB a 1 000 KB
            heure = int(np.clip(np.random.normal(16, 4), 8, 23))
            weekend = random.choices([0, 1], weights=[65, 35])[0]

        elif classe == 2:  # Medias_et_Captures
            ext = random.choices(['png', 'jpg', 'mp4', 'mp3', 'ogg', 'gif'], weights=[35, 30, 15, 8, 7, 5])[0]
            if est_vague:
                base = random.choice([f"{random.randint(100000, 999999)}", f"img_{random.randint(100, 9999)}", f"media_{random.randint(10, 999)}"])
            else:
                base = random.choice(['Screenshot', 'Capture_ecran', 'Photo_Vacances', 'Video_Clip', 'Voice_Message', 'Wallpaper_HD', 'Musique_Audio', 'Image_Fond'])
                if random.random() < 0.5:
                    base += f"_{random.randint(1, 9999)}"
            if ext in ['png', 'jpg', 'gif', 'ogg']:
                taille = np.random.lognormal(mean=5.5, sigma=1.3)   # ~30 KB a 3 000 KB
            else:
                taille = np.random.lognormal(mean=8.2, sigma=1.2)   # ~1 000 KB a 40 000 KB
            heure = int(np.clip(np.random.normal(19, 4), 9, 23))
            weekend = random.choices([0, 1], weights=[50, 50])[0]

        elif classe == 3:  # Projets_et_Code
            ext = random.choices(['py', 'c', 'json', 'csv', 'sql', 'js', 'md'], weights=[30, 15, 15, 12, 10, 10, 8])[0]
            if i < len(noms_s2_code):
                base = noms_s2_code[i]
            else:
                base = random.choice(['main_script', 'config_app', 'train_model', 'utils_data', 'server_api', 'index_web'])
            if random.random() < 0.4:
                base += f"_{random.randint(1, 2026)}"
            taille = np.random.lognormal(mean=2.8, sigma=1.1)       # ~1 KB a 150 KB
            heure = int(np.clip(np.random.normal(15, 5), 0, 23))
            weekend = random.choices([0, 1], weights=[70, 30])[0]

        else:  # Classe 4 : Installateurs_et_Archives
            ext = random.choices(['exe', 'zip', 'msi', 'rar', 'iso'], weights=[35, 35, 15, 10, 5])[0]
            if est_vague:
                base = f"{random.choice(['app', 'pack', 'bundle', 'archive', 'dl'])}_{random.randint(1, 999)}"
            else:
                base = random.choice(['setup_app_win64', 'Installer_Windows', 'archive_backup', 'driver_update', 'software_x64', 'patch_temp', 'program_release'])
                if random.random() < 0.5:
                    base += f"_{random.randint(1, 50)}"
            if ext in ['zip', 'rar']:
                taille = np.random.lognormal(mean=7.5, sigma=1.8)   # ~100 KB a 100 000 KB
            else:
                taille = np.random.lognormal(mean=10.5, sigma=1.2)  # ~10 000 KB a 500 000 KB
            heure = random.randint(0, 23)
            weekend = random.choices([0, 1], weights=[60, 40])[0]

        # Augmentation des donnees
        suffixe = random.choice(suffixes_augmentation)
        nom_complet = base + suffixe + "." + ext
        taille = round(max(0.5, taille * np.random.uniform(0.85, 1.15)), 2)

        name_len, digit_r, spec_cnt, code_syn, kw_t, kw_f, kw_m, kw_s = extraire_colonnes_nom(nom_complet)

        lignes.append({
            'file_name': nom_complet,
            'file_extension': ext,
            'file_size_kb': taille,
            'name_length': name_len,
            'digit_ratio': digit_r,
            'special_char_cnt': spec_cnt,
            'has_code_syntax': code_syn,
            'creation_hour': heure,
            'is_weekend': weekend,
            'kw_score_travail': kw_t,
            'kw_score_finance': kw_f,
            'kw_score_media': kw_m,
            'kw_score_setup': kw_s,
            'target_folder': classe
        })

df_complet = pd.DataFrame(lignes)
df_complet = df_complet.sample(frac=1, random_state=42).reset_index(drop=True)
df_complet.to_csv("dataset_fichiers.csv", index=False)

print("Dataset general cree avec succes : dataset_fichiers.csv")
print("Dimensions :", df_complet.shape)