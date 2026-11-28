<div align="center">
  <img src="app_icon_preview.png" alt="SmartSort IA Logo" width="120" />
  <h1>SmartSort IA</h1>
  <p><strong>Agent Windows local de tri automatique de fichiers propulsé par l'IA (Random Forest & K-Means).</strong></p>

  <p>
    <a href="https://github.com/2738720/SmartSort-IA/releases/latest">
      <img src="https://img.shields.io/github/v/release/2738720/SmartSort-IA?style=for-the-badge&color=2563EB" alt="Latest Release" />
    </a>
    <img src="https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6?style=for-the-badge&logo=windows" alt="Windows" />
    <img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
    <img src="https://img.shields.io/badge/License-MIT-22C55E?style=for-the-badge" alt="MIT License" />
  </p>

  <p>
    <a href="https://github.com/2738720/SmartSort-IA/releases/latest"><strong>⬇ Télécharger l'installateur Windows (.exe)</strong></a>
  </p>
</div>

---

## Aperçu

**SmartSort IA** surveille automatiquement ton dossier *Téléchargements* (ou n'importe quel dossier Windows) et organise tes fichiers localement, sans connexion Internet ni envoi de données dans le cloud.

![Interface SmartSort IA](assets/screenshot.png)

---

## Fonctionnalités

* **3 moteurs d'intelligence artificielle au choix :**
  * **Supervisé (`Random Forest`)** — Classe les fichiers en temps réel dans 5 catégories (`Documents_Travail_Etudes`, `Finances_et_Administratif`, `Medias_et_Captures`, `Projets_et_Code`, `Installateurs_et_Archives`) à partir de 12 attributs extraits localement.
  * **Auto-Dossiers (`TF-IDF + K-Means`)** — Apprentissage non supervisé qui regroupe les fichiers similaires et crée automatiquement les noms de dossiers.
  * **Hybride** — Trie d'abord avec `Random Forest`, puis organise automatiquement les sous-dossiers par sujet avec `K-Means`.
* **Sécurité & Contrôle total :**
  * **Mode Simulation** optionnel pour prévisualiser le tri avant tout déplacement.
  * **Bouton `Reverse` persistant** (`historique_tri.json`) qui restaure tous les fichiers à leur emplacement exact et supprime les dossiers vides créés, même après redémarrage.
  * **Seuil de confiance ajustable** et activation/désactivation par catégorie.
* **Conçu pour Windows 11 :**
  * Interface moderne (`CustomTkinter`) avec thèmes **Sombre / Clair / Système**.
  * **Multilingue (6 langues)** avec détection automatique de Windows et changement en direct.
  * **Arrière-plan & zone de notification (`pystray`)** avec instance unique (empêche les doublons).
  * **Planification éco-énergie (0 % CPU en veille)** : de 30 secondes à 1 fois par semaine, ou intervalle personnalisé.

---

## Installation (Utilisateur Windows)

Aucune installation de Python n'est requise.

1. Rends-toi dans la section **[Releases](https://github.com/2738720/SmartSort-IA/releases/latest)**.
2. Télécharge **`SmartSort_IA_Setup.exe`**.
3. Lance l'installateur *(si Windows SmartScreen s'affiche : clique sur **Informations complémentaires** → **Exécuter quand même**)*.

---

## Installation (Développeur / Code source)

```powershell
git clone [https://github.com/2738720/SmartSort-IA.git](https://github.com/2738720/SmartSort-IA.git)
cd SmartSort-IA
pip install -r requirements.txt
