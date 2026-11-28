import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import joblib

from sklearn.preprocessing import LabelEncoder, StandardScaler, label_binarize
from sklearn.model_selection import train_test_split, GridSearchCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC
from sklearn.naive_bayes import GaussianNB
from sklearn.decomposition import PCA
from sklearn.pipeline import make_pipeline
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, roc_curve, auc

from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import Dense, Dropout
from tensorflow.keras import regularizers
from tensorflow.keras.callbacks import EarlyStopping
from tensorflow.keras.utils import to_categorical

# 1. CHARGEMENT ET PREPARATION DES DONNEES
df = pd.read_csv("dataset_fichiers.csv")
df = df.drop(columns=['file_name']).drop_duplicates().dropna()

# encodage de la colonne categorie file_extension
le = LabelEncoder()
df['file_extension'] = le.fit_transform(df['file_extension'])
noms_colonnes = list(df.columns[:-1])
noms_classes = [
    '0: Travail_Etudes',
    '1: Finances_Admin',
    '2: Medias_Captures',
    '3: Projets_Code',
    '4: Install_Archives'
]
X = df.iloc[:, :-1].values
y = df.iloc[:, -1].values

# Division 80% train, 10% validation, 10% test
X_train, X_temp, y_train, y_temp = train_test_split(X, y, test_size=0.20, random_state=42, stratify=y)
X_val, X_test, y_val, y_test = train_test_split(X_temp, y_temp, test_size=0.50, random_state=42, stratify=y_temp)

print(f"Tailles -> Train: {len(X_train)}, Validation: {len(X_val)}, Test: {len(X_test)}")

# Standardisation des echelles (fit juste sur Train)
sc = StandardScaler()
X_train = sc.fit_transform(X_train)
X_val = sc.transform(X_val)
X_test = sc.transform(X_test)

# 2. MODELE MACHINE LEARNING 1: NAIVE BAYES (base)
print("\n--- 1. NAIVE BAYES (GaussianNB) ---")
nb_model = GaussianNB()
nb_model.fit(X_train, y_train)
y_pred_nb = nb_model.predict(X_test)
print("Accuracy Naive Bayes:", round(accuracy_score(y_test, y_pred_nb) * 100, 2), "%")
print(classification_report(y_test, y_pred_nb, target_names=noms_classes))

# 3. MODELE ML 2: FORET ALEATOIRE (Principal)
print("\n--- 2. FORET ALEATOIRE (RandomForestClassifier) ---")
rf_model = RandomForestClassifier(n_estimators=100, max_depth=12, random_state=42)
rf_model.fit(X_train, y_train)
y_pred_rf_train = rf_model.predict(X_train)
y_pred_rf = rf_model.predict(X_test)
print("Accuracy Train Random Forest:", round(accuracy_score(y_train, y_pred_rf_train) * 100, 2), "%")
print("Accuracy Test Random Forest :", round(accuracy_score(y_test, y_pred_rf) * 100, 2), "%")
print(classification_report(y_test, y_pred_rf, target_names=noms_classes))

# 4. MODELE ML 3: SVM (RBF + GridSearchCV + test PCA)
print("\n--- 3. SVM (SVC avec noyau RBF et GridSearchCV) ---")
param_grid = {'C': [1, 10], 'gamma': [0.01, 0.1]}
grid = GridSearchCV(SVC(kernel='rbf', probability=True, random_state=42), param_grid, cv=3)
grid.fit(X_train, y_train)
svm_model = grid.best_estimator_
y_pred_svm = svm_model.predict(X_test)
print("Meilleurs parametres SVM:", grid.best_params_)
print("Accuracy Test SVM:", round(accuracy_score(y_test, y_pred_svm) * 100, 2), "%")
print(classification_report(y_test, y_pred_svm, target_names=noms_classes))

# test de reduction de dimension avec PCA + SVM
pca_svm = make_pipeline(PCA(n_components=8), SVC(kernel='rbf', C=grid.best_params_['C'], gamma=grid.best_params_['gamma']))
pca_svm.fit(X_train, y_train)
y_pred_pca_svm = pca_svm.predict(X_test)
print("Accuracy Test SVM avec PCA (8 composantes) :", round(accuracy_score(y_test, y_pred_pca_svm) * 100, 2), "%")

# 5. RESEAU DE NEURONES KERAS
print("\n--- 4. RESEAU DE NEURONES (Keras) ---")
y_train_cat = to_categorical(y_train, num_classes=5)
y_val_cat = to_categorical(y_val, num_classes=5)
y_test_cat = to_categorical(y_test, num_classes=5)

nn_model = Sequential()
nn_model.add(Dense(64, input_dim=12, activation='relu', kernel_regularizer=regularizers.l2(0.001)))
nn_model.add(Dropout(0.2))
nn_model.add(Dense(32, activation='relu', kernel_regularizer=regularizers.l2(0.001)))
nn_model.add(Dropout(0.2))
nn_model.add(Dense(5, activation='softmax'))

nn_model.compile(loss='categorical_crossentropy', optimizer='adam', metrics=['accuracy'])

# Arret pour eviter le surapprentissage
es = EarlyStopping(monitor='val_loss', mode='min', patience=5, restore_best_weights=True, verbose=1)

history = nn_model.fit(
    X_train, y_train_cat,
    validation_data=(X_val, y_val_cat),
    epochs=100,
    batch_size=32,
    callbacks=[es],
    verbose=1
)

loss_test, acc_test = nn_model.evaluate(X_test, y_test_cat, verbose=0)
y_pred_nn_probs = nn_model.predict(X_test, verbose=0)
y_pred_nn = np.argmax(y_pred_nn_probs, axis=1)

print("Accuracy Test Reseau de Neurones Keras:", round(acc_test * 100, 2), "%")
print(classification_report(y_test, y_pred_nn, target_names=noms_classes))


# 6. GENERATION DES 4 GRAPHIQUES FINAUX

# Graphique 1: Matrice de confusion en couleurs (Random Forest)
plt.figure(figsize=(8, 6))
cm = confusion_matrix(y_test, y_pred_rf)
sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', xticklabels=noms_classes, yticklabels=noms_classes)
plt.title("Matrice de confusion - Foret Aleatoire (Test)")
plt.xlabel("Classe predite")
plt.ylabel("Vraie classe")
plt.tight_layout()
plt.savefig("graph1_matrice_confusion.png")
plt.show()

# Graphique 2: Courbes ROC et score AUC
y_test_bin = label_binarize(y_test, classes=[0, 1, 2, 3, 4])
y_prob_rf = rf_model.predict_proba(X_test)

plt.figure(figsize=(8, 6))
for i in range(5):
    fpr, tpr, _ = roc_curve(y_test_bin[:, i], y_prob_rf[:, i])
    roc_auc = auc(fpr, tpr)
    plt.plot(fpr, tpr, label=f"{noms_classes[i]} (AUC = {roc_auc:.3f})")

plt.plot([0, 1], [0, 1], 'k--', label="Hasard (AUC = 0.500)")
plt.xlabel("Taux de Faux Positifs (FPR)")
plt.ylabel("Taux de Vrais Positifs (TPR)")
plt.title("Courbes ROC multiclasse - Foret Aleatoire")
plt.legend(loc="lower right")
plt.tight_layout()
plt.savefig("graph2_courbe_roc.png")
plt.show()

# Graphique 3: Importance des colonnes
feature_imp = pd.Series(rf_model.feature_importances_, index=noms_colonnes).sort_values(ascending=True)
plt.figure(figsize=(9, 6))
feature_imp.plot(kind='barh', color='steelblue')
plt.title("Importance des 12 attributs (Foret Aleatoire)")
plt.xlabel("Score d'importance (Gini)")
plt.tight_layout()
plt.savefig("graph3_importance_attributs.png")
plt.show()

# Graphique 4: Courbes d'entrainement Keras (Loss et Accuracy par epoch)
plt.figure(figsize=(12, 5))

plt.subplot(1, 2, 1)
plt.plot(history.history['loss'], 'bo', label='Training loss')
plt.plot(history.history['val_loss'], 'b-', label='Validation loss')
plt.title('Training et Validation Loss (Keras)')
plt.xlabel('Epochs')
plt.ylabel('Loss')
plt.legend()

plt.subplot(1, 2, 2)
plt.plot(history.history['accuracy'], 'bo', label='Training accuracy')
plt.plot(history.history['val_accuracy'], 'b-', label='Validation accuracy')
plt.title('Training et Validation Accuracy (Keras)')
plt.xlabel('Epochs')
plt.ylabel('Accuracy')
plt.legend()

plt.tight_layout()
plt.savefig("graph4_courbes_keras.png")
plt.show()

# 7. SAUVEGARDE DES MODELES
joblib.dump(rf_model, "modele_random_forest.sav")
joblib.dump(sc, "scaler_standard.sav")
joblib.dump(le, "encoder_extension.sav")
nn_model.save("modele_keras.keras")
print("\nModeles sauvegardes avec succes!")

# Petit test rapide sur un nouveau fichier
# Ex.: un petit PDF (ext='pdf', 120 KB, nom de 20 chars, 30% chiffres, score finance=0.9)
ext_pdf = le.transform(['pdf'])[0]
nouveau_fichier = np.array([[ext_pdf, 120.0, 20, 0.30, 2, 1, 15, 0, 0.05, 0.90, 0.02, 0.01]])
nouveau_fichier_scaled = sc.transform(nouveau_fichier)
pred_rf = rf_model.predict(nouveau_fichier_scaled)[0]
pred_nn = np.argmax(nn_model.predict(nouveau_fichier_scaled, verbose=0), axis=1)[0]
print(f"\nTest sur une facture PDF -> Random Forest predit : {noms_classes[pred_rf]}")
print(f"Test sur une facture PDF -> Keras predit         : {noms_classes[pred_nn]}")