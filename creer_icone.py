import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

S = 1024  # Haute resolution (supersampling pour des bords ultra nets)


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_color(c1, c2, t):
    return tuple(int(lerp(c1[i], c2[i], t)) for i in range(len(c1)))


def bezier_curve(p0, p1, p2, p3, steps=90):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        x = u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def ajouter_avec_lueur(base, calque, rayon_flou=18, intensite=1.0):
    if rayon_flou > 0:
        lueur = calque.filter(ImageFilter.GaussianBlur(rayon_flou))
        if intensite != 1.0:
            r, g, b, a = lueur.split()
            a = a.point(lambda v: min(255, int(v * intensite)))
            lueur = Image.merge("RGBA", (r, g, b, a))
        base = Image.alpha_composite(base, lueur)
    return Image.alpha_composite(base, calque)


def creer_fond_degrade():
    y, x = np.mgrid[0:S, 0:S].astype(np.float32)
    cx, cy = S * 0.5, S * 0.44
    dist = np.sqrt((x - cx) ** 2 + (y - cy) ** 2) / (S * 0.72)
    dist = np.clip(dist, 0.0, 1.0)

    # Centre bleu nuit profond -> bords obsidienne
    c_centre = np.array([18, 30, 62], dtype=np.float32)
    c_bord = np.array([6, 9, 20], dtype=np.float32)

    rgb = c_centre * (1 - dist[..., None]) + c_bord * dist[..., None]
    alpha = np.full((S, S, 1), 255, dtype=np.float32)
    arr = np.concatenate([rgb, alpha], axis=-1).astype(np.uint8)
    return Image.fromarray(arr, mode="RGBA")


def dessiner_couche_isometrique(base, cy, w, h, epaisseur, col_face, col_cote_g, col_cote_d, col_bord):
    cx = S // 2
    calque = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(calque)

    haut = (cx, cy - h / 2)
    droite = (cx + w / 2, cy)
    bas = (cx, cy + h / 2)
    gauche = (cx - w / 2, cy)

    # Tranches 3D (epaisseur de la plaque de verre)
    d.polygon([gauche, bas, (bas[0], bas[1] + epaisseur), (gauche[0], gauche[1] + epaisseur)], fill=col_cote_g)
    d.polygon([droite, bas, (bas[0], bas[1] + epaisseur), (droite[0], droite[1] + epaisseur)], fill=col_cote_d)

    # Surface superieure translucide
    d.polygon([haut, droite, bas, gauche], fill=col_face)

    # Reflet interne subtil
    w_in, h_in = w * 0.86, h * 0.84
    d.polygon(
        [(cx, cy - h_in / 2), (cx + w_in / 2, cy), (cx, cy + h_in / 2), (cx - w_in / 2, cy)],
        outline=(255, 255, 255, 45),
        width=2
    )

    # Contour lumineux
    d.line([haut, droite, bas, gauche, haut], fill=col_bord, width=5, joint="curve")
    d.line([(gauche[0], gauche[1] + epaisseur), (bas[0], bas[1] + epaisseur), (droite[0], droite[1] + epaisseur)],
           fill=col_bord, width=4)

    return ajouter_avec_lueur(base, calque, rayon_flou=14, intensite=0.75)


def dessiner_ruban(base, p0, p1, p2, p3, w_debut, w_fin, col_haut, col_bas):
    pts = bezier_curve(p0, p1, p2, p3, steps=90)
    calque = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(calque)

    normales = []
    for i in range(len(pts)):
        p_prev = pts[max(0, i - 1)]
        p_next = pts[min(len(pts) - 1, i + 1)]
        dx = p_next[0] - p_prev[0]
        dy = p_next[1] - p_prev[1]
        norm = math.hypot(dx, dy) or 1.0
        normales.append((-dy / norm, dx / norm))

    for i in range(len(pts) - 1):
        t0 = i / (len(pts) - 1)
        t1 = (i + 1) / (len(pts) - 1)
        w0 = lerp(w_debut, w_fin, t0) / 2.0
        w1 = lerp(w_debut, w_fin, t1) / 2.0

        x0, y0 = pts[i]
        nx0, ny0 = normales[i]
        x1, y1 = pts[i + 1]
        nx1, ny1 = normales[i + 1]

        poly = [
            (x0 + nx0 * w0, y0 + ny0 * w0),
            (x0 - nx0 * w0, y0 - ny0 * w0),
            (x1 - nx1 * w1, y1 - ny1 * w1),
            (x1 + nx1 * w1, y1 + ny1 * w1),
        ]
        col = lerp_color(col_haut, col_bas, (t0 + t1) / 2.0)
        d.polygon(poly, fill=col)

    return ajouter_avec_lueur(base, calque, rayon_flou=12, intensite=0.7)


def dessiner_prisme(base):
    cx = S // 2
    sommet = (cx, 105)
    gauche = (325, 368)
    droite = (699, 368)
    centre_avant = (cx, 305)
    centre_bas = (cx, 438)

    calque = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(calque)

    # Facettes inferieures (profondeur interne)
    d.polygon([gauche, centre_avant, centre_bas], fill=(37, 99, 235, 115))
    d.polygon([droite, centre_avant, centre_bas], fill=(124, 58, 237, 115))

    # Facettes superieures principales
    d.polygon([sommet, gauche, centre_avant], fill=(14, 165, 233, 185))
    d.polygon([sommet, droite, centre_avant], fill=(139, 92, 246, 175))

    # Reflet cristallin sur la face gauche
    d.polygon([sommet, (418, 248), centre_avant], fill=(186, 230, 253, 120))
    # Reflet cristallin sur la face droite
    d.polygon([sommet, (606, 248), centre_avant], fill=(233, 213, 255, 110))

    # Aretes lumineuses
    d.line([sommet, gauche, centre_bas, droite, sommet], fill=(125, 211, 252, 245), width=6)
    d.line([gauche, centre_avant, droite], fill=(224, 242, 254, 235), width=5)
    d.line([sommet, centre_avant, centre_bas], fill=(255, 255, 255, 230), width=5)

    # Point lumineux au sommet
    d.ellipse((sommet[0] - 12, sommet[1] - 12, sommet[0] + 12, sommet[1] + 12), fill=(255, 255, 255, 230))

    return ajouter_avec_lueur(base, calque, rayon_flou=20, intensite=0.9)


def dessiner_eclats(base):
    calque = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(calque)

    # (points du triangle, couleur, plein ou contour)
    eclats = [
        ([(208, 275), (275, 245), (255, 322)], (56, 189, 248, 235), False),
        ([(305, 140), (355, 122), (342, 175)], (34, 211, 238, 235), False),
        ([(265, 385), (300, 372), (292, 412)], (192, 132, 252, 220), False),
        ([(725, 285), (812, 260), (770, 345)], (196, 181, 253, 235), False),
        ([(650, 145), (695, 138), (668, 182)], (56, 189, 248, 235), False),
        ([(718, 200), (748, 192), (735, 225)], (168, 85, 247, 230), True),
        ([(242, 212), (262, 205), (254, 226)], (168, 85, 247, 220), True),
        ([(725, 388), (750, 378), (742, 408)], (56, 189, 248, 220), True),
    ]

    for pts, col, plein in eclats:
        if plein:
            d.polygon(pts, fill=col)
        else:
            d.polygon(pts, fill=(col[0], col[1], col[2], 45))
            d.line(pts + [pts[0]], fill=col, width=6, joint="curve")

    return ajouter_avec_lueur(base, calque, rayon_flou=12, intensite=0.85)


def generer_icone():
    img = creer_fond_degrade()

    # Halo d'ambiance central (bleu/cyan/violet)
    halo = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    dh = ImageDraw.Draw(halo)
    dh.ellipse((240, 140, 784, 660), fill=(37, 99, 235, 75))
    dh.ellipse((300, 520, 724, 900), fill=(6, 182, 212, 70))
    dh.ellipse((460, 220, 820, 620), fill=(168, 85, 247, 55))
    halo = halo.filter(ImageFilter.GaussianBlur(90))
    img = Image.alpha_composite(img, halo)

    # 1. Trois couches cristallines alignees en bas
    img = dessiner_couche_isometrique(
        img, cy=832, w=510, h=148, epaisseur=18,
        col_face=(109, 40, 217, 130),
        col_cote_g=(76, 29, 149, 210),
        col_cote_d=(139, 92, 246, 200),
        col_bord=(196, 181, 253, 235)
    )
    img = dessiner_couche_isometrique(
        img, cy=776, w=510, h=148, epaisseur=18,
        col_face=(14, 165, 233, 135),
        col_cote_g=(3, 105, 161, 215),
        col_cote_d=(56, 189, 248, 205),
        col_bord=(125, 211, 252, 240)
    )
    img = dessiner_couche_isometrique(
        img, cy=720, w=510, h=148, epaisseur=18,
        col_face=(56, 189, 248, 145),
        col_cote_g=(14, 116, 144, 215),
        col_cote_d=(103, 232, 249, 210),
        col_bord=(224, 242, 254, 250)
    )

    # 2. Rubans neuraux entrelaces (du prisme vers les couches)
    # Ruban bleu cobalt (arriere)
    img = dessiner_ruban(
        img,
        p0=(465, 360), p1=(310, 495), p2=(680, 560), p3=(495, 725),
        w_debut=34, w_fin=48,
        col_haut=(59, 130, 246, 215), col_bas=(37, 99, 235, 190)
    )
    # Ruban violet lumineux
    img = dessiner_ruban(
        img,
        p0=(555, 355), p1=(720, 470), p2=(330, 565), p3=(535, 725),
        w_debut=36, w_fin=52,
        col_haut=(192, 132, 252, 230), col_bas=(129, 140, 248, 200)
    )
    # Ruban cyan central (avant-plan)
    img = dessiner_ruban(
        img,
        p0=(512, 340), p1=(365, 455), p2=(665, 585), p3=(512, 728),
        w_debut=42, w_fin=56,
        col_haut=(103, 232, 249, 245), col_bas=(34, 211, 238, 215)
    )

    # 3. Prisme origami lumineux en haut
    img = dessiner_prisme(img)

    # 4. Eclats geometriques flottants
    img = dessiner_eclats(img)

    # 5. Masque coins arrondis style Windows 11 + bordure verre subtile
    masque = Image.new("L", (S, S), 0)
    ImageDraw.Draw(masque).rounded_rectangle((0, 0, S - 1, S - 1), radius=220, fill=255)
    img.putalpha(masque)

    bordure = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(bordure).rounded_rectangle(
        (4, 4, S - 5, S - 5), radius=216, outline=(148, 163, 184, 70), width=6
    )
    img = Image.alpha_composite(img, bordure)

    # Export apercu PNG + icone Windows multi-tailles (.ico)
    img.resize((512, 512), Image.Resampling.LANCZOS).save("app_icon_preview.png")

    icon_256 = img.resize((256, 256), Image.Resampling.LANCZOS)
    icon_256.save(
        "app_icon.ico",
        format="ICO",
        sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
    )
    print("Succes ! Fichiers crees : app_icon.ico et app_icon_preview.png")


if __name__ == "__main__":
    generer_icone()