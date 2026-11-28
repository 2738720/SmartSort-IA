import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt
from sklearn.preprocessing import LabelEncoder

# 1. charger le dataset
df = pd.read_csv("dataset_fichiers.csv")
print("Valeurs manquantes avant nettoyage:")
print(df.isnull().sum())

# 2. nettoyage: enlever le nom brut, les doublons et les cases vides
df_propre = df.drop(columns=['file_name'])
df_propre = df_propre.drop_duplicates()
df_propre = df_propre.dropna()

# 3. encodage de l'extension (texte à chiffre)
le = LabelEncoder()
df_propre['file_extension'] = le.fit_transform(df_propre['file_extension'])

print("\nDimensions apres nettoyage :", df_propre.shape)
print(df_propre.head())

# 4. matrice de correlation
plt.figure(figsize=(11, 8))
sns.heatmap(df_propre.corr(), annot=True, fmt=".2f", cmap="Blues")
plt.title("Matrice de correlation des 12 attributs et de la cible")
plt.tight_layout()
plt.savefig("eda_correlation.png")
plt.show()

# 5. histogrammes des variables
df_propre.hist(figsize=(14, 10), bins=20)
plt.suptitle("Distribution des variables du dataset")
plt.tight_layout()
plt.savefig("eda_histogrammes.png")
plt.show()

# 6. Boite a moustaches sur la taille par classe
plt.figure(figsize=(9, 5))
sns.boxplot(x='target_folder', y='file_size_kb', data=df_propre)
plt.yscale('log')
plt.title("Taille des fichiers (KB) selon la classe cible (0 a 4)")
plt.tight_layout()
plt.savefig("eda_boxplot_taille.png")
plt.show()