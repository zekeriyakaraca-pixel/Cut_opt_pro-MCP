import math
import random
import time
from collections import defaultdict
from datetime import datetime

from backend.config import get_kg_m
from backend.i18n import tr

def _log():
    from backend.log import log
    return log


# ═══════════════════════════════════════════════════════════════════════════
#  KESİM OPTİMİZASYON MOTORU  —  3 Katmanlı Profesyonel Sistem
#
#  ① Greedy    — FFD/BFD/WFD çoklu başlangıç + 2-opt post-process
#  ② CG / LP   — Column Generation + scipy HiGHS solver (Linear Programming)
#  ③ GA        — Genetic Algorithm (OX-crossover, swap+reverse mutation)
#  ④ B&B       — Branch & Bound (küçük örnekler için tam optimal)
#
#  Otomatik seçim:
#    n ≤ 15  → B&B + CG + GA + Greedy
#    n ≤ 60  → CG + GA + Greedy
#    n > 60  → GA + Greedy
#
#  Döner: en iyi sonucu veren algoritmanın adı + çubuk listesi
# ═══════════════════════════════════════════════════════════════════════════


# ─────────────────────────────────────────────────────────────────────────
#  ORTAK YARDIMCILAR
# ─────────────────────────────────────────────────────────────────────────
def _skor(cubuklar):
    """(cubuk_sayisi, toplam_fire) — küçük = daha iyi."""
    return (len(cubuklar), sum(b for b, _ in cubuklar))


def _sonuc_listesi(cubuklar, stok_boyu):
    return [
        {"cubuk_no":   i + 1,
         "kesimler":   k,
         "kullanilan": stok_boyu - r,
         "fire":       r,
         "stok_boyu":  stok_boyu,
         "verimlilik": round((stok_boyu - r) / stok_boyu * 100, 1)}
        for i, (r, k) in enumerate(cubuklar)
    ]


# ─────────────────────────────────────────────────────────────────────────
#  ① GREEDY — FFD / BFD / WFD  +  2-opt post-process
# ─────────────────────────────────────────────────────────────────────────
def kesim_uzunluk(item):
    """Kesim kaydindan uzunlugu okur; 2 veya 3 elemanli tuple destekler."""
    if isinstance(item, dict):
        return item.get("uzunluk", 0)
    return item[0] if len(item) > 0 else 0


def kesim_poz(item):
    """Kesim kaydindan poz bilgisini okur; 2 veya 3 elemanli tuple destekler."""
    if isinstance(item, dict):
        return item.get("poz", "")
    return item[1] if len(item) > 1 else ""


def kesim_aciklama(item):
    """Kesim kaydindaki opsiyonel aciklamayi okur."""
    if isinstance(item, dict):
        return item.get("aciklama", "")
    return item[2] if len(item) > 2 else ""


def _yerlesim(parcalar_flat, stok_boyu, fire_payi, mod="best_fit"):
    """Basit greedy yerleştirici.
    mod: 'best_fit' | 'first_fit' | 'worst_fit'"""
    cubuklar = []
    for item in parcalar_flat:
        u = item[0]
        uygun = [(i, cubuklar[i][0]) for i in range(len(cubuklar))
                 if cubuklar[i][0] >= u + fire_payi]
        if uygun:
            if mod == "best_fit":
                i = min(uygun, key=lambda x: x[1])[0]
            elif mod == "worst_fit":
                i = max(uygun, key=lambda x: x[1])[0]
            else:
                i = uygun[0][0]
            bos, kes = cubuklar[i]
            cubuklar[i] = (bos - u - fire_payi, kes + [item])
        else:
            cubuklar.append((stok_boyu - u - fire_payi, [item]))
    return cubuklar


def _erit_cubuk(cubuklar, hedef_idx, fire_payi):
    """Hedef çubuğun tüm parçalarını diğerlerine sığdırmayı dener."""
    c = [(b, list(k)) for b, k in cubuklar]
    for item in list(c[hedef_idx][1]):
        u = item[0]
        uygun = [(j, c[j][0]) for j in range(len(c))
                 if j != hedef_idx and c[j][0] >= u + fire_payi]
        if not uygun:
            return None
        j = min(uygun, key=lambda x: x[1])[0]
        bos, kes = c[j]
        c[j] = (bos - u - fire_payi, kes + [item])
    del c[hedef_idx]
    return c


def _erit_iteratif(cubuklar, fire_payi):
    """En az dolu çubuklardan başlayarak iteratif silme dener."""
    c = list(cubuklar)
    for _ in range(len(c) + 1):
        if len(c) <= 1:
            break
        sirali = sorted(range(len(c)), key=lambda i: -c[i][0])
        eritildi = False
        for hedef in sirali:
            yeni = _erit_cubuk(c, hedef, fire_payi)
            if yeni is not None:
                c = yeni
                eritildi = True
                break
        if not eritildi:
            break
    return c


def _post_islem(cubuklar, fire_payi, max_iter=600):
    """Erit + relocate + swap + tekrar erit."""
    c = _erit_iteratif([(b, list(k)) for b, k in cubuklar], fire_payi)

    # ── Relocate: parçayı daha iyi çubuğa taşı
    for _ in range(max_iter):
        bulunan = False
        for i in sorted(range(len(c)), key=lambda x: -c[x][0]):
            bos_i, kes_i = c[i]
            for ki in range(len(kes_i)):
                item = kes_i[ki]
                u = item[0]
                uygun = [(j, c[j][0]) for j in range(len(c))
                         if j != i and c[j][0] >= u + fire_payi]
                if not uygun:
                    continue
                j = min(uygun, key=lambda x: x[1])[0]
                if len(kes_i) == 1 or (bos_i + u + fire_payi) + (c[j][0] - u - fire_payi) < bos_i + c[j][0]:
                    yeni_ki = kes_i[:ki] + kes_i[ki+1:]
                    c[i] = (bos_i + u + fire_payi, yeni_ki)
                    c[j] = (c[j][0] - u - fire_payi, c[j][1] + [item])
                    c = [(b, k) for b, k in c if k]
                    bulunan = True
                    break
            if bulunan:
                break
        if not bulunan:
            break

    # ── Swap: iki çubuk arasında parça takas et
    for _ in range(max_iter):
        bulunan = False
        for i in range(len(c)):
            bos_i, kes_i = c[i]
            for ki in range(len(kes_i)):
                item_i = kes_i[ki]
                ui = item_i[0]
                for j in range(i + 1, len(c)):
                    bos_j, kes_j = c[j]
                    for kj in range(len(kes_j)):
                        item_j = kes_j[kj]
                        uj = item_j[0]
                        nb_i = bos_i + ui - uj
                        nb_j = bos_j + uj - ui
                        if nb_i >= 0 and nb_j >= 0 and nb_i + nb_j < bos_i + bos_j:
                            kes_i[ki] = item_j
                            kes_j[kj] = item_i
                            c[i] = (nb_i, kes_i)
                            c[j] = (nb_j, kes_j)
                            bulunan = True
                            break
                        
                    if bulunan: break
                if bulunan: break
            if bulunan: break
        if not bulunan:
            break

    return _erit_iteratif(c, fire_payi)


def _greedy_coz(flat, stok_boyu, fire_payi):
    yari  = stok_boyu // 2
    uc    = stok_boyu // 3
    buyuk = sorted([p for p in flat if p[0] >  yari], key=lambda x: -x[0])
    kucuk = sorted([p for p in flat if p[0] <= yari], key=lambda x: -x[0])
    ub    = sorted([p for p in flat if p[0] >  2*uc], key=lambda x: -x[0])
    uk    = sorted([p for p in flat if p[0] <= 2*uc], key=lambda x: -x[0])
    sb    = sorted(flat, key=lambda x: -x[0])
    sk    = sorted(flat, key=lambda x:  x[0])
    sg    = sorted(flat, key=lambda x: (-x[0], x[1]))
    sp    = sorted(flat, key=lambda x: (x[1], -x[0]))

    adaylar = [
        _yerlesim(sb, stok_boyu, fire_payi, "first_fit"),
        _yerlesim(sb, stok_boyu, fire_payi, "best_fit"),
        _yerlesim(sb, stok_boyu, fire_payi, "worst_fit"),
        _yerlesim(sk, stok_boyu, fire_payi, "best_fit"),
        _yerlesim(sg, stok_boyu, fire_payi, "best_fit"),
        _yerlesim(sp, stok_boyu, fire_payi, "best_fit"),
        _yerlesim(buyuk + kucuk, stok_boyu, fire_payi, "best_fit"),
        _yerlesim(kucuk + buyuk, stok_boyu, fire_payi, "best_fit"),
        _yerlesim(ub + uk,       stok_boyu, fire_payi, "best_fit"),
        _yerlesim(uk + ub,       stok_boyu, fire_payi, "best_fit"),
    ]
    rng = random.Random(42)
    for _ in range(60):
        p = list(flat); rng.shuffle(p)
        adaylar.append(_yerlesim(p, stok_boyu, fire_payi, "best_fit"))

    return _post_islem(min(adaylar, key=_skor), fire_payi)


# ─────────────────────────────────────────────────────────────────────────
#  ② CG / LP — Column Generation + HiGHS LP Solver
#
#  Kesim stoku problemi (Cutting Stock Problem) için endüstriyel standart:
#  1. Başlangıç pattern seti (her tipten tek boyunda)
#  2. Restricted Master Problem (RMP) → LP çöz → dual fiyatlar al
#  3. Pricing subproblem → knapsack ile "kazançlı yeni pattern" üret
#  4. Yeni pattern ekle, LP yeniden çöz — kazançlı pattern kalmayana dek
#  5. Kesirli LP çözümünü tamsayıya çevir: floor + BFD ile kalan talep
# ─────────────────────────────────────────────────────────────────────────
def _knapsack_dp(efektif_boylar, degerler, kapasite):
    """Bounded knapsack DP — GCD ile normalize edilmiş kapasite (hız optimizasyonu).
    Herbir parça tipi birden fazla kullanılabilir (unbounded).
    """
    m = len(efektif_boylar)
    if m == 0 or kapasite <= 0:
        return defaultdict(int), 0.0

    # GCD normalizasyonu: tüm boyların GCD'siyle kapasiteyi küçült
    g = efektif_boylar[0]
    for b in efektif_boylar[1:]:
        while b:
            g, b = b, g % b
    g     = max(1, g)
    kap_n = kapasite // g
    boy_n = [b // g for b in efektif_boylar]

    dp  = [0.0] * (kap_n + 1)
    sec = [None] * (kap_n + 1)
    for c in range(1, kap_n + 1):
        for i in range(m):
            if boy_n[i] <= c:
                val = dp[c - boy_n[i]] + degerler[i]
                if val > dp[c] + 1e-9:
                    dp[c] = val
                    sec[c] = i

    secilen = defaultdict(int)
    c = kap_n
    while c > 0 and sec[c] is not None:
        i = sec[c]
        secilen[i] += 1
        c -= boy_n[i]
    return secilen, dp[kap_n]


def _cg_coz(tipler, talepler, stok_boyu, fire_payi, sure_siniri=8.0):
    """
    Column Generation ile LP tabanlı optimizasyon.
    tipler   : [(uzunluk, poz), ...]   — benzersiz parça tipleri
    talepler : [adet, ...]             — her tipin toplam adedi
    """
    try:
        from scipy.optimize import linprog
    except ImportError:
        _log().warning("scipy bulunamadi — CG atlaniyor")
        return None

    t0 = time.perf_counter()
    m  = len(tipler)
    if m == 0:
        return []

    # Efektif boy: parça boyu + testere payı
    efektif = [tipler[i][0] + fire_payi for i in range(m)]

    # ── Başlangıç pattern seti: her tipten tek pattern (diagonal matris)
    # A[j][i] = pattern j'deki tip i'nin adedi
    A = []
    for i in range(m):
        pat = [0] * m
        kapasite_mm = stok_boyu - fire_payi   # son kesimde fire_payi yok
        pat[i] = max(1, kapasite_mm // efektif[i])
        A.append(pat)

    # ── Column Generation döngüsü — n'e göre adaptif limit
    max_iter  = 80 if m <= 10 else (150 if m <= 20 else 300)
    stagnasyon_limit = 12
    son_J = len(A)
    for iterasyon in range(max_iter):
        if time.perf_counter() - t0 > sure_siniri * 0.75:
            break
        # Yeni pattern eklenmiyorsa erken dur
        if iterasyon > stagnasyon_limit and len(A) == son_J:
            break
        if iterasyon % stagnasyon_limit == 0:
            son_J = len(A)

        J = len(A)

        # RMP: min Σxj  s.t.  Σ A[j][i]*xj >= talep[i]  ∀i,  xj >= 0
        # linprog min form: min c^T x  s.t. A_ub x <= b_ub  (>= → negate)
        c_lp  = [1.0] * J
        A_ub  = [[-A[j][i] for j in range(J)] for i in range(m)]
        b_ub  = [-float(talepler[i]) for i in range(m)]
        bounds = [(0.0, None)] * J

        res = linprog(c_lp, A_ub=A_ub, b_ub=b_ub,
                      bounds=bounds, method="highs")
        if res.status != 0:
            _log().warning(f"CG LP hatasi iterasyon {iterasyon}: status={res.status}")
            break

        # Dual değerler (shadow prices): ineqlin.marginals
        duals = list(res.ineqlin.marginals)
        # linprog >= kısıtını -A x <= -b olarak verdiğimizden dual işareti düzeltme:
        pi = [max(0.0, -duals[i]) for i in range(m)]

        # ── Pricing: knapsack ile reduced cost < 0 olan yeni pattern bul
        # Reduced cost yeni pattern için: 1 - Σ pi[i]*adet[i]
        # En küçük reduced cost → en büyük Σ pi[i]*adet[i] — knapsack çöz
        secilen, obj = _knapsack_dp(efektif, pi, stok_boyu)
        if obj <= 1.0 + 1e-6:
            # Kazançlı yeni pattern yok → optimal LP çözümüne ulaşıldı
            break

        yeni_pat = [secilen.get(i, 0) for i in range(m)]

        # Aynı pattern varsa ekleme (döngü önleme)
        if yeni_pat not in A:
            A.append(yeni_pat)

    # ── Final LP çöz (tüm üretilen patternlerle)
    J = len(A)
    c_lp  = [1.0] * J
    A_ub  = [[-A[j][i] for j in range(J)] for i in range(m)]
    b_ub  = [-float(talepler[i]) for i in range(m)]

    res = linprog(c_lp, A_ub=A_ub, b_ub=b_ub,
                  bounds=[(0.0, None)] * J, method="highs")
    if res.status != 0:
        return None

    # ── LP çözümünü tamsayıya çevir: FLOOR yöntemi
    # Floor ile bazı talepler karşılanmayabilir → kalanı BFD ile tamamla
    x_floor = [max(0, int(v + 1e-9)) for v in res.x]   # güvenli floor

    # LP pattern'lerinden çubukları doğrudan oluştur
    cubuklar = []
    karsilandi = [0] * m

    for j in range(J):
        for _ in range(x_floor[j]):
            kes       = []
            kalan_bos = stok_boyu
            gecerli   = True
            for i in range(m):
                for _ in range(A[j][i]):
                    if kalan_bos < tipler[i][0] + fire_payi:
                        gecerli = False  # pattern sığmıyor (sayısal hata)
                        break
                    kes.append(tipler[i])
                    kalan_bos -= tipler[i][0] + fire_payi
                if not gecerli:
                    break
            if gecerli and kes:
                cubuklar.append((kalan_bos, kes))
                for i in range(m):
                    karsilandi[i] += A[j][i]

    # ── Karşılanmayan talebi mevcut çubuklara sığdır, sığmazsa yeni çubuk aç
    kalan_flat = []
    for i in range(m):
        eksik = talepler[i] - karsilandi[i]
        for _ in range(max(0, eksik)):
            kalan_flat.append(tipler[i])

    if kalan_flat:
        for item in kalan_flat:
            u = item[0]
            # Önce mevcut çubuklara best-fit sığdır
            uygun = [(ci, cubuklar[ci][0]) for ci in range(len(cubuklar))
                     if cubuklar[ci][0] >= u + fire_payi]
            if uygun:
                ci = min(uygun, key=lambda x: x[1])[0]
                bos, kes = cubuklar[ci]
                cubuklar[ci] = (bos - u - fire_payi, kes + [item])
            else:
                # Yeni çubuk aç
                cubuklar.append((stok_boyu - u - fire_payi, [item]))

    sonuc = _post_islem(cubuklar, fire_payi)
    _log().info(f"CG: {iterasyon+1} iterasyon, {J} pattern → "
                f"{len(sonuc)} cubuk, fire={sum(b for b,_ in sonuc)}mm, "
                f"{round(time.perf_counter()-t0, 2)}s")
    return sonuc


# ─────────────────────────────────────────────────────────────────────────
#  ③ GA — Genetic Algorithm
#
#  Kromozom: flat listesinin indeks permütasyonu [0..n-1]
#  Fitness:  BFD(krom) → (cubuk_sayisi, toplam_fire) → negatif skor
#  Crossover: Order Crossover (OX) — sıra koruma
#  Mutasyon: swap + reverse-segment
# ─────────────────────────────────────────────────────────────────────────
def _ga_fitness(krom_idx, flat, stok_boyu, fire_payi):
    perm = [flat[i] for i in krom_idx]
    c    = _yerlesim(perm, stok_boyu, fire_payi, "best_fit")
    n, f = _skor(c)
    return -(n * 1_000_000 + f)   # negatif → maksimize edilebilir


def _ox_crossover(p1, p2, rng):
    """Order Crossover (OX) — indeks tabanlı, tekrarsız permütasyon."""
    n = len(p1)
    if n < 2:
        return list(p1)
    a, b = sorted(rng.sample(range(n), 2))
    filho        = [None] * n
    filho[a:b+1] = p1[a:b+1]
    segmento     = set(p1[a:b+1])
    ptr          = (b + 1) % n
    for gene in p2[b+1:] + p2[:b+1]:
        if gene not in segmento:
            filho[ptr] = gene
            segmento.add(gene)
            ptr = (ptr + 1) % n
    # Sayısal güvenlik: None kalan pozisyonları doldur
    eksik = [g for g in p2 if g not in set(x for x in filho if x is not None)]
    ei = 0
    for i in range(n):
        if filho[i] is None and ei < len(eksik):
            filho[i] = eksik[ei]; ei += 1
    return filho


def _mutasyon(krom, rng, p_swap=0.20, p_rev=0.10):
    k = list(krom)
    n = len(k)
    if n < 2:
        return k
    if rng.random() < p_swap:
        i, j = rng.sample(range(n), 2)
        k[i], k[j] = k[j], k[i]
    if rng.random() < p_rev and n >= 3:
        i, j = sorted(rng.sample(range(n), 2))
        k[i:j+1] = k[i:j+1][::-1]
    return k


def _ga_coz(flat, stok_boyu, fire_payi,
            pop_boyut=None, nesil=500, sure_siniri=4.0):
    n = len(flat)
    if n == 0:
        return []

    # Adaptif popülasyon boyutu
    if pop_boyut is None:
        pop_boyut = 80 if n <= 20 else (120 if n <= 50 else 150)

    rng  = random.Random(7)
    idx  = list(range(n))

    # ── Başlangıç popülasyonu
    # Deterministik seed'ler: büyük→küçük, küçük→büyük, poz bazlı
    boylar_desc = sorted(idx, key=lambda i: -flat[i][0])
    boylar_asc  = sorted(idx, key=lambda i:  flat[i][0])
    poz_desc    = sorted(idx, key=lambda i: (flat[i][1], -flat[i][0]))

    pop = [boylar_desc, boylar_asc, poz_desc]
    while len(pop) < pop_boyut:
        p = list(idx); rng.shuffle(p)
        pop.append(p)

    def fit(krom):
        return _ga_fitness(krom, flat, stok_boyu, fire_payi)

    en_iyi_krom = list(boylar_desc)
    en_iyi_fit  = fit(en_iyi_krom)
    t0          = time.perf_counter()
    stagnasyon  = 0

    for nesil_no in range(nesil):
        if time.perf_counter() - t0 > sure_siniri:
            break
        if stagnasyon > 40:   # erken dur — platoya ulaşıldı
            break

        # Fitness hesapla + elit seç
        scored = sorted([(fit(k), k) for k in pop], key=lambda x: -x[0])
        if scored[0][0] > en_iyi_fit:
            en_iyi_fit  = scored[0][0]
            en_iyi_krom = list(scored[0][1])
            stagnasyon  = 0
        else:
            stagnasyon += 1

        elit_n   = max(3, pop_boyut // 6)
        yeni_pop = [list(f[1]) for f in scored[:elit_n]]

        # Turnuva seçimi + OX crossover + mutasyon
        while len(yeni_pop) < pop_boyut:
            t1 = max(rng.sample(scored, min(4, len(scored))), key=lambda x: x[0])[1]
            t2 = max(rng.sample(scored, min(4, len(scored))), key=lambda x: x[0])[1]
            yeni_pop.append(_mutasyon(_ox_crossover(t1, t2, rng), rng))
        pop = yeni_pop

    sonuc = _post_islem(
        _yerlesim([flat[i] for i in en_iyi_krom], stok_boyu, fire_payi, "best_fit"),
        fire_payi
    )
    _log().info(f"GA: {len(sonuc)} cubuk, fire={sum(b for b,_ in sonuc)}mm, "
                f"nesil={nesil_no+1}, {round(time.perf_counter()-t0, 2)}s")
    return sonuc


# ─────────────────────────────────────────────────────────────────────────
#  ④ B&B — Branch & Bound (küçük örnekler için tam optimal)
#
#  Dallanma: parçaları büyükten küçüğe işle, her parçayı
#            mevcut bir çubuğa veya yeni çubuğa ata
#  Alt sınır: kalan parçaların toplam hacminden hesaplanan gevşek sınır
#  Budama:    mevcut en iyi > mevcut + alt_sinir ise dal kes
# ─────────────────────────────────────────────────────────────────────────
def _bb_coz(flat, stok_boyu, fire_payi, sure_siniri=5.0):
    n = len(flat)
    if n == 0:
        return []

    # Büyükten küçüğe sırala
    sirali  = sorted(flat, key=lambda x: -x[0])
    boylar  = [item[0] for item in sirali]
    poz_bilgileri = [item[1:] for item in sirali] # (pz, *extra)

    # Başlangıç üst sınırı: greedy çözüm
    ilk      = _yerlesim(sirali, stok_boyu, fire_payi, "best_fit")
    en_iyi   = [[(b, list(k)) for b, k in ilk]]
    ust_sinir = [len(ilk)]
    t0        = time.perf_counter()

    # Önden hesap: kümülatif kalan parça hacimleri (hızlı alt sınır için)
    kalan_hacim = [0] * (n + 1)
    for i in range(n - 1, -1, -1):
        kalan_hacim[i] = kalan_hacim[i + 1] + boylar[i] + fire_payi

    def alt_sinir(idx, cubuklar):
        """Kalan parçalar için alt sınır: kalan hacim / stok boyu."""
        kalan = kalan_hacim[idx]
        # Mevcut çubuklardaki boş alana sığabilecek miktarı düş
        for bos, _ in cubuklar:
            if kalan <= 0:
                break
            kalan = max(0, kalan - bos)
        return math.ceil(kalan / stok_boyu) if kalan > 0 else 0

    def bb(idx, cubuklar):
        if time.perf_counter() - t0 > sure_siniri:
            return
        if idx == n:
            if len(cubuklar) < ust_sinir[0]:
                en_iyi[0]    = [(b, list(k)) for b, k in cubuklar]
                ust_sinir[0] = len(cubuklar)
            return

        # Budama: mevcut durum zaten en iyi kadar kötü
        if len(cubuklar) + alt_sinir(idx, cubuklar) >= ust_sinir[0]:
            return

        u  = boylar[idx]
        pb = poz_bilgileri[idx] # (pz, *extra)
        item = (u, *pb)

        # Simetri kırma: aynı boş alana sahip çubukları tek tut
        denenen_boslar = set()

        # Önce mevcut çubuklara yerleştirmeyi dene (verimlilik sırasıyla)
        for ci in sorted(range(len(cubuklar)), key=lambda i: cubuklar[i][0]):
            bos, kes = cubuklar[ci]
            if bos >= u + fire_payi:
                if bos in denenen_boslar:
                    continue   # aynı dolulukta çubuğu tekrar deneme
                denenen_boslar.add(bos)
                cubuklar[ci] = (bos - u - fire_payi, kes + [item])
                bb(idx + 1, cubuklar)
                cubuklar[ci] = (bos, kes)

        # Yeni çubuk aç (budama geçerli ise)
        if len(cubuklar) + 1 + alt_sinir(idx + 1, cubuklar) < ust_sinir[0]:
            cubuklar.append((stok_boyu - u - fire_payi, [item]))
            bb(idx + 1, cubuklar)
            cubuklar.pop()

    bb(0, [])

    sonuc = _post_islem(en_iyi[0], fire_payi)
    _log().info(f"B&B: {len(sonuc)} cubuk, fire={sum(b for b,_ in sonuc)}mm, "
                f"{round(time.perf_counter()-t0, 2)}s")
    return sonuc


# ─────────────────────────────────────────────────────────────────────────
#  ANA FONKSİYON
# ─────────────────────────────────────────────────────────────────────────
def optimize_kesim(parcalar, stok_boyu, fire_payi=3):
    """
    1D Cutting Stock optimizasyonu.
    parcalar : [(uzunluk, adet, poz), ...]
    Döner    : [{"cubuk_no", "kesimler", "kullanilan", "fire",
                 "stok_boyu", "verimlilik"}, ...]
    """
    # ── Giriş doğrulaması
    if stok_boyu <= 0:
        raise ValueError(f"Stok boyu sifir/negatif: {stok_boyu}")
    if fire_payi < 0:
        raise ValueError(f"Testere payi negatif: {fire_payi}")
    if not parcalar:
        raise ValueError("Parca listesi bos")
    for item in parcalar:
        u = item[0]
        a = item[1]
        pz = item[2]
        if u <= 0:
            raise ValueError(f"Parca uzunlugu sifir/negatif: poz={pz}")
        if u > stok_boyu:
            raise ValueError(f"Parca stok boyundan buyuk: poz={pz}, {u}>{stok_boyu}")
        if a <= 0:
            raise ValueError(f"Parca adedi sifir/negatif: poz={pz}")

    flat = [
        (u, pz, extra[0]) if extra and extra[0] else (u, pz)
        for u, a, pz, *extra in parcalar
        for _ in range(a)
    ]
    n    = len(flat)
    _log().info(f"optimize_kesim: n={n} parca, stok={stok_boyu}, fire_payi={fire_payi}")

    adaylar = []
    t_toplam = time.perf_counter()

    # ── ① Greedy — her zaman çalışır
    gr = _greedy_coz(flat, stok_boyu, fire_payi)
    adaylar.append(("Greedy", gr))

    # Teorik alt sınır (gevşek) — eşleşiyorsa diğer algoritmalar gerekmiyor
    mat_toplam = sum(item[0] + fire_payi for item in flat)
    teori_min  = -(-mat_toplam // stok_boyu)
    if len(gr) <= teori_min:
        _log().info("Greedy teorik minimale ulasti — diger algoritmalar atlaniyor")
        return _sonuc_listesi(gr, stok_boyu)

    # Kucuk islerde SciPy/CG yukunu almadan cik.
    if n <= 20:
        bb = _bb_coz(flat, stok_boyu, fire_payi, sure_siniri=4.0)
        if bb:
            adaylar.append(("B&B", bb))

        en_iyi_isim, en_iyi = min(adaylar, key=lambda x: _skor(x[1]))
        fire_t = sum(b for b, _ in en_iyi)
        verim = round((1 - fire_t / (len(en_iyi) * stok_boyu)) * 100, 1) if en_iyi else 0
        _log().info(
            f"Secilen algoritma: {en_iyi_isim} - "
            f"{len(en_iyi)} cubuk, fire={fire_t}mm, %{verim} verim, "
            f"{round(time.perf_counter()-t_toplam, 2)}s"
        )
        return _sonuc_listesi(en_iyi, stok_boyu)

    # ── ② Column Generation — n ≤ 80
    if n <= 80:
        tipler   = list(dict.fromkeys(flat))
        talepler = [flat.count(t) for t in tipler]
        cg = _cg_coz(tipler, talepler, stok_boyu, fire_payi, sure_siniri=3.0)
        if cg:
            adaylar.append(("CG/LP", cg))

    # ── ③ Genetic Algorithm — adaptif n eşiği
    # n > 5000 : Greedy zaten teorik minimale çok yakın (%99+), GA sadece zaman harcar → atla
    # n > 1000 : GA çok kısa çalışır (1.5s), iyileşme beklenmez
    # n > 400  : GA orta süre (2.5s)
    # n ≤ 400  : GA normal süre (3.0s)
    if n > 5000:
        _log().info(f"GA atlandi: n={n} > 5000 (Greedy yeterli, zaman tasarrufu)")
    else:
        if n > 1000:
            ga_sure = 1.5
        elif n > 400:
            ga_sure = 2.5
        elif n <= 25:
            ga_sure = 1.0
        elif n <= 60:
            ga_sure = 1.5
        else:
            ga_sure = 3.0
        ga = _ga_coz(flat, stok_boyu, fire_payi, sure_siniri=ga_sure)
        if ga:
            adaylar.append(("GA", ga))

    # ── En iyi seç
    en_iyi_isim, en_iyi = min(
        adaylar, key=lambda x: _skor(x[1])
    )
    fire_t = sum(b for b, _ in en_iyi)
    verim  = round((1 - fire_t / (len(en_iyi) * stok_boyu)) * 100, 1) if en_iyi else 0
    _log().info(
        f"Secilen algoritma: {en_iyi_isim} — "
        f"{len(en_iyi)} cubuk, fire={fire_t}mm, %{verim} verim, "
        f"{round(time.perf_counter()-t_toplam, 2)}s"
    )
    return _sonuc_listesi(en_iyi, stok_boyu)


def duzenle_plist(parcalar_tuple):
    grp = defaultdict(int)
    for item in parcalar_tuple:
        uzunluk = kesim_uzunluk(item)
        poz     = kesim_poz(item)
        aciklama = kesim_aciklama(item)
        anahtar = (uzunluk, poz, aciklama) if aciklama else (uzunluk, poz)
        grp[anahtar] += 1
    return [(key[0], adet, key[1], *key[2:]) for key, adet in grp.items()]

# ─────────────────────────────────────────────
#  GRUPLAMA YARDIMCISI
# ─────────────────────────────────────────────
def grupla_kesimler(sonuc_listesi, parcalar_data=None):
    """Aynı kesim kombinasyonuna sahip çubukları gruplar.
    Döner: [(adet, kesimler_str, stok_boyu, kullanilan, fire, verimlilik), ...]"""
    try:
        # Poz -> Açıklama haritası (Eğer data verilmişse)
        ac_map = {}
        if parcalar_data:
            for p in parcalar_data:
                pz = str(p.get("poz", ""))
                ac = p.get("aciklama", "")
                if pz and ac:
                    ac_map[pz] = ac

        gruplar = defaultdict(list)
        for s in sonuc_listesi:
            anahtar = (s.get("stok_boyu", 0),
                       tuple(sorted(s.get("kesimler", []), key=lambda x: -kesim_uzunluk(x))))
            gruplar[anahtar].append(s)
        satirlar = []
        for (sb, kesim_tuple), cubuklar in gruplar.items():
            adet         = len(cubuklar)
            parts_str = []
            for item in kesim_tuple:
                u = kesim_uzunluk(item)
                pz = str(kesim_poz(item))
                ac = kesim_aciklama(item) or ac_map.get(pz, "")
                s = f"{u}mm ({pz})"
                if ac:
                    s += f" [{ac}]"
                parts_str.append(s)
            kesimler_str = "  +  ".join(parts_str)
            satirlar.append((adet, kesimler_str, sb,
                             cubuklar[0].get("kullanilan", 0),
                             cubuklar[0].get("fire", 0),
                             cubuklar[0].get("verimlilik", 0.0)))
        satirlar.sort(key=lambda x: -x[0])
        return satirlar
    except Exception as e:
        _log().error(f"grupla_kesimler hatası: {e}")
        return []

# ─────────────────────────────────────────────
#  TXT RAPOR ÜRETİCİ
#  stok_boylari: {profil: int}  — her profil kendi boyunu kullanır
# ─────────────────────────────────────────────
def rapor_olustur(tum_sonuclar, stok_boylari, fire_payi, parcalar_data,
                  proje_bilgileri=None, min_fire=0, stok_data=None):
    """Kesim planı ve malzeme listesi TXT metinleri üretir.
    stok_boylari: {profil: stok_boyu_int}  — profil bazlı
    min_fire: bu mm'den kısa fire "kullanılabilir artık" sayılmaz, hurda raporlanır
    Döner: (kesim_text, malzeme_text)"""
    _log().debug(f"rapor_olustur: {len(tum_sonuclar)} profil, min_fire={min_fire}")
    # Geriye uyumluluk: eski çağrılar tek int geçebilir
    _log().debug(f"operator_karti: {len(tum_sonuclar)} profil")
    if isinstance(stok_boylari, int):
        _sb = stok_boylari
        stok_boylari = {p: _sb for p in tum_sonuclar}

    proje      = proje_bilgileri or {}
    proje_ismi = proje.get("proje_ismi",     tr("proje_varsayilan_isim")) or tr("proje_varsayilan_isim")
    firma_ismi = proje.get("firma_ismi",     "") or ""
    yuklenici  = proje.get("yuklenici_firma","") or ""
    hazirlayan = proje.get("hazirlayan",     "") or ""
    zaman      = datetime.now().strftime("%d.%m.%Y  %H:%M")
    A1 = "=" * 90
    A2 = "-" * 90

    try:
        _ = tum_sonuclar.items()  # erken kontrol
    except AttributeError as e:
        _log().error(f"rapor_olustur: tum_sonuclar geçersiz: {e}")
        return ("RAPOR HATASI: Geçersiz veri yapısı.", "")

    def baslik():
        ln = [A1, f"  {tr('rpr_proje'):<14}: {proje_ismi}"]
        if firma_ismi:  ln.append(f"  {tr('rpr_firma'):<14}: {firma_ismi}")
        if yuklenici:   ln.append(f"  {tr('rpr_yuklenici'):<14}: {yuklenici}")
        if hazirlayan:  ln.append(f"  {tr('rpr_hazirlayan'):<14}: {hazirlayan}")
        ln.append(f"  {tr('rpr_tarih'):<14}: {zaman}")
        if min_fire > 0:
            ln.append(f"  {tr('rpr_min_fire')}: {min_fire} mm")
        ln.append(A1)
        return ln

    def fire_turu(fire_mm):
        if min_fire > 0 and fire_mm < min_fire:
            return tr("rpr_hurda")
        return tr("rpr_artik") if fire_mm > 0 else "-"

    # ── KESİM PLANI
    kl = []
    kl.extend(baslik())
    kl.append(f"  {tr('rpr_profil_kesim_plani')}")
    kl.append(f"  {tr('rpr_testere_payi')}: {fire_payi} mm"
              + (f"   |   {tr('rpr_min_kullanilabilir_fire')}: {min_fire} mm" if min_fire > 0 else ""))
    kl.append(A1)
    for profil, sonuc in tum_sonuclar.items():
        tc = len(sonuc)
        tf = sum(s["fire"] for s in sonuc)
        ov = round(sum(s["verimlilik"] for s in sonuc) / tc, 1)
        # min_fire ayrımı
        if min_fire > 0:
            f_artik = sum(s["fire"] for s in sonuc if s["fire"] >= min_fire)
            f_hurda = sum(s["fire"] for s in sonuc if s["fire"] <  min_fire)
        kl.append("")
        kl.append(f"  | {tr('rpr_profil')} : {profil}")
        kl.append(A2)
        kl.append(f"  {tr('rpr_col_adet'):<8} {tr('rpr_col_kesimler'):<46} "
                  f"{tr('rpr_col_stok_boyu'):<12} {tr('rpr_col_kull'):<12} {tr('rpr_col_fire'):<10} {tr('rpr_col_fire_turu'):<14} {tr('rpr_col_verim')}")
        kl.append(A2)
        for adet, ks, sb, kull, fire, verim in grupla_kesimler(sonuc, parcalar_data):
            ft = fire_turu(fire)
            kl.append(f"  {str(adet)+'x':<8} {ks:<46} {sb:<12} {kull:<12} {fire:<10} {ft:<14} %{verim}")
        kl.append(A2)
        ozet = (f"  {tr('rpr_ozet')}  >  {tr('rpr_toplam_cubuk')}: {tc}   |   "
                f"{tr('rpr_toplam_fire')}: {tf} mm   |   {tr('rpr_ort_verimlilik')}: %{ov}")
        if min_fire > 0:
            ozet += (f"\n         {tr('rpr_kullanilabilir_artik')}: {f_artik} mm   |   "
                     f"{tr('rpr_hurda_fire')}: {f_hurda} mm")
        kl.append(ozet)
        kl.append("")
    kl.append(A1)
    kesim_text = "\n".join(kl)

    # ── MALZEME İHTİYAÇ LİSTESİ
    ml = []
    ml.extend(baslik())
    ml.append(f"  {tr('rpr_malzeme_listesi')}")
    ml.append(f"  {tr('rpr_profil_sayisi')}: {len(tum_sonuclar)}")
    ml.append(A1)
    ml.append("")
    ml.append(f"  {'#':<5} {tr('rpr_col_profil'):<18} {tr('rpr_col_kalite'):<12} {tr('rpr_col_stok_boyu'):<12} "
              f"{tr('rpr_col_cubuk'):<14} {tr('rpr_col_toplam_boy'):<14} {tr('rpr_col_fire_mm'):<16} {tr('rpr_col_agirlik'):<16} {tr('rpr_col_maliyet')}")
    ml.append(A2)

    tgc = tgb = tgf_artik = tgf_hurda = tgk = tmm = 0
    for idx, (profil, sonuc) in enumerate(tum_sonuclar.items(), 1):
        for sb_val, grp_sonuc in _grupla_stok_boyu(sonuc).items():
            tc  = len(grp_sonuc)
            tf_artik = sum(s["fire"] for s in grp_sonuc if min_fire == 0 or s["fire"] >= min_fire)
            tf_hurda = sum(s["fire"] for s in grp_sonuc if min_fire > 0  and s["fire"] <  min_fire)
            tf  = tf_artik + tf_hurda
            tbm = round((tc * sb_val) / 1000, 2)
            kal = next((p.get("kalite", "S235JR")
                        for p in parcalar_data if p["cinsi"] == profil), "S235JR")
            kgm = get_kg_m(profil)
            tkg = round(tbm * kgm, 2)
            if min_fire > 0:
                fire_str = f"{tf_artik} mm {tr('rpr_artik')} + {tf_hurda} mm {tr('rpr_hurda')}"
            else:
                fire_str = f"{tf} mm"
            # Maliyet: stok_data'da bu profil+kalite+stok_boyu için fiyat_m ara
            fiyat_m = 0.0
            if stok_data:
                for s in stok_data:
                    if (s.get("cinsi") == profil and
                            s.get("kalite", "S235JR") == kal and
                            s.get("stok_boyu") == sb_val and
                            s.get("fiyat_m", 0) > 0):
                        fiyat_m = s["fiyat_m"]
                        break
            maliyet = round(tbm * fiyat_m, 2) if fiyat_m > 0 else 0.0
            maliyet_str = f"{maliyet:.2f} TL" if fiyat_m > 0 else "-"
            ml.append(f"  {idx:<5} {profil:<18} {kal:<12} {sb_val} mm    "
                      f"{tc} {tr('rpr_adet')}      {tbm} m         {fire_str:<28}  {tkg:<16} {maliyet_str}")
            tgc += tc; tgb += tbm
            tgf_artik += tf_artik; tgf_hurda += tf_hurda; tgk += tkg; tmm += tc * sb_val
            tgmaliyet = locals().get("tgmaliyet", 0) + maliyet

    tgf = tgf_artik + tgf_hurda
    fire_orani = round((tgf / tmm * 100), 2) if tmm > 0 else 0.0
    ml.append(A2)
    tgmaliyet = locals().get("tgmaliyet", 0)
    ml.append(f"  {tr('rpr_genel_toplam')}  >  {tgc} {tr('rpr_cubuk')}   |   {round(tgb,2)} m   |   "
              f"{tgf} mm {tr('rpr_fire')}   |   {round(tgk,2)} kg" +
              (f"   |   {round(tgmaliyet,2)} TL" if tgmaliyet > 0 else ""))
    if min_fire > 0:
        ml.append(f"  {tr('rpr_fire_dagilimi')}  >  {tr('rpr_kullanilabilir_artik')}: {tgf_artik} mm   |   "
                  f"{tr('rpr_hurda_fire')}: {tgf_hurda} mm   ({tr('rpr_min_esik')}: {min_fire} mm)")
    ml.append(f"  {tr('rpr_toplam_fire_orani')}  >  %{fire_orani}  ({tgf} mm / {tmm} mm {tr('rpr_toplam')})")
    ml.append("")
    ml.append(A1)
    ml.append("")
    ml.append(f"  {tr('rpr_parca_bazli_dokum')}")
    ml.append(A1)
    for profil in tum_sonuclar:
        pp = [p for p in parcalar_data if p["cinsi"] == profil]
        ml.append(f"\n  | [ {profil} ]")
        ml.append(f"  {tr('rpr_col_poz_no'):<14} {tr('rpr_col_uzunluk'):<18} {tr('rpr_col_adet'):<10} {tr('rpr_col_kalite')}")
        ml.append("  " + "-" * 55)
        ta = 0
        for p in pp:
            ml.append(f"  {p['poz']:<14} {p['uzunluk']:<18} "
                      f"{p['adet']:<10} {p.get('kalite','S235JR')}")
            ta += p["adet"]
        ml.append(f"  {'─'*55}")
        ml.append(f"  {tr('rpr_col_toplam'):<14} {'': <18} {ta} {tr('rpr_adet')}")
    ml.append("")
    ml.append(A1)
    return kesim_text, "\n".join(ml)


def _grupla_stok_boyu(sonuc_listesi):
    """Aynı stok_boyu'na sahip çubukları {stok_boyu: [sonuc,...]} dict'e toplar."""
    grp = defaultdict(list)
    for s in sonuc_listesi:
        grp[s.get("stok_boyu", 6000)].append(s)
    return dict(grp)


# ─────────────────────────────────────────────
#  YENİ FORMAT — OptiCut benzeri TXT raporu
#  Tek profil için: Stocks / Pieces / Layouts
# ─────────────────────────────────────────────
def kesim_raporu_profil(profil, sonuc_listesi, parcalar_data,
                        stok_data, fire_payi, proje_bilgileri=None, min_fire=0):
    """OptiCut benzeri TXT rapor — tek profil için.
    Döner: str"""
    proje      = proje_bilgileri or {}
    proje_ismi = proje.get("proje_ismi",      "Proje 1") or "Proje 1"
    firma_ismi = proje.get("firma_ismi",      "") or ""
    yuklenici  = proje.get("yuklenici_firma", "") or ""
    hazirlayan = proje.get("hazirlayan",      "") or ""
    zaman      = datetime.now().strftime("%d.%m.%Y  %H:%M")
    SEP        = "-" * 77

    # Profil adını * formatına çevir (SHS80x80x8 → SHS80*80*8)
    def fmt_p(p):
        return p.replace("x", "*").replace("X", "*")
    profil_fmt = fmt_p(profil)

    # ── Stok verileri
    stok_boylar = {}   # {stok_boyu: {qty, cost_bar, priority, comment}}
    for s in (stok_data or []):
        if s.get("cinsi") != profil:
            continue
        sb  = s.get("stok_boyu", 6000)
        qty = s.get("adet", 0)
        cost_bar = s.get("fiyat_m", 0.0) * sb / 1000.0
        if sb not in stok_boylar:
            stok_boylar[sb] = {"qty": qty, "cost_bar": cost_bar,
                               "priority": 0, "comment": ""}
        else:
            stok_boylar[sb]["qty"] += qty

    # Standart boydan gelen çubuklar stok_data'da olmayabilir — ekle
    used_by_sb = defaultdict(int)
    for s in sonuc_listesi:
        used_by_sb[s.get("stok_boyu", 6000)] += 1
    for sb, used in used_by_sb.items():
        if sb not in stok_boylar:
            fiyat_m = next((s.get("fiyat_m", 0.0) for s in sonuc_listesi
                            if s.get("stok_boyu") == sb), 0.0)
            stok_boylar[sb] = {"qty": used, "cost_bar": fiyat_m * sb / 1000.0,
                               "priority": 0, "comment": ""}

    # Stok etiketleri A, B, C …
    labels = {sb: chr(ord("A") + i)
              for i, sb in enumerate(sorted(stok_boylar))}

    # ── Parça kullanım sayıları {poz: used_qty}
    poz_used = defaultdict(int)
    for s in sonuc_listesi:
        for item in s.get("kesimler", []):
            poz = kesim_poz(item)
            poz_used[str(poz)] += 1

    profil_parcalar = [p for p in parcalar_data if p.get("cinsi") == profil]

    # ── İstatistikler
    toplam_cubuk  = len(sonuc_listesi)
    toplam_kull   = sum(s.get("kullanilan", 0) for s in sonuc_listesi)
    toplam_boy_mm = sum(s.get("stok_boyu",  0) for s in sonuc_listesi)
    utilization   = round(toplam_kull / toplam_boy_mm * 100, 2) if toplam_boy_mm else 0.0
    toplam_maliyet = sum(
        stok_boylar.get(s.get("stok_boyu", 6000), {}).get("cost_bar", 0.0)
        for s in sonuc_listesi
    )

    ln = []

    # ── Başlık
    ln.append(f"Cost Optimize            : YES")
    ln.append(f"Measure                  : mm")
    ln.append(f"Blade Width              : {fire_payi}mm")
    if min_fire > 0:
        ln.append(f"Min. Usable Rest         : {min_fire}mm")
    if proje_ismi not in ("", "Proje 1"):
        ln.append(f"Project                  : {proje_ismi}")
    if firma_ismi:
        ln.append(f"Firm                     : {firma_ismi}")
    if yuklenici:
        ln.append(f"Subcontractor            : {yuklenici}")
    if hazirlayan:
        ln.append(f"Prepared By              : {hazirlayan}")
    ln.append(f"Date                     : {zaman}")
    ln.append("")
    ln.append("")

    # ── Stocks
    ln.append("Stocks:")
    ln.append("")
    ln.append(f"{'Label':<20}{'Stocks Type':<20}{'Length':<10}"
              f"{'Cost':<10}{'Qty.':<10}{'USED':<10}{'REST':<12}{'Priority':<12}Comment")
    ln.append("")
    for sb in sorted(stok_boylar):
        info     = stok_boylar[sb]
        lbl      = labels[sb]
        qty      = info["qty"]
        used     = used_by_sb.get(sb, 0)
        rest     = max(0, qty - used)
        cost_val = info["cost_bar"]
        cost_str = f"{int(cost_val)}" if cost_val == int(cost_val) else f"{cost_val:.2f}"
        comment  = info.get("comment", "")
        ln.append(f"{lbl:<20}{profil_fmt:<20}{sb:<10}"
                  f"{cost_str:<10}{qty:<10}{used:<10}{rest:<12}{info['priority']:<12}{comment}")
    ln.append("")
    ln.append(f"USED Qty.: {toplam_cubuk}")
    ln.append("")

    # ── Pieces
    ln.append("Pieces:")
    ln.append("")
    ln.append(f"{'Label':<20}{'Stocks Type':<20}{'Length':<10}"
              f"{'Qty':<10}{'Max Qty':<10}{'Used Qty':<12}Comment")
    ln.append("")
    for p in sorted(profil_parcalar, key=lambda x: -x.get("uzunluk", 0)):
        poz     = str(p.get("poz", ""))
        uzunluk = p.get("uzunluk", 0)
        adet    = p.get("adet", 0)
        used_q  = poz_used.get(poz, 0)
        kalite  = p.get("kalite", "S235JR")
        acik    = p.get("aciklama", "")
        ln.append(f"{poz:<20}{profil_fmt:<20}{uzunluk:<10}"
                  f"{adet:<10}{adet:<10}{used_q:<12}{kalite} {acik}")
    ln.append("")

    # ── Layouts
    ln.append("Layouts")
    ln.append("")
    for cubuk in sonuc_listesi:
        no   = cubuk.get("cubuk_no", 0)
        sb   = cubuk.get("stok_boyu", 6000)
        fire = cubuk.get("fire", 0)
        lbl  = labels.get(sb, "A")

        ln.append(f"[{no}]")
        ln.append(SEP)
        ln.append(f"{lbl:<20}{profil_fmt:<20}{sb:<12}1")

        # Poz -> Açıklama haritası (Bu profil için)
        ac_map = {}
        for p in parcalar_data:
            if p.get("cinsi") == profil:
                ac_map[str(p.get("poz", ""))] = p.get("aciklama", "")

        # Kesimler: poz bazında grupla, uzundan kısaya
        poz_grp = {}
        for item in sorted(cubuk.get("kesimler", []), key=lambda x: -kesim_uzunluk(x)):
            uzunluk = kesim_uzunluk(item)
            poz = str(kesim_poz(item))
            if poz not in poz_grp:
                poz_grp[poz] = [uzunluk, 0]
            poz_grp[poz][1] += 1
        for poz, (uz, cnt) in sorted(poz_grp.items(), key=lambda x: -x[1][0]):
            ac = ac_map.get(poz, "")
            s = f"          {poz:<20}{uz} X {cnt}"
            if ac: s += f" [{ac}]"
            ln.append(s)

        ln.append(f"Left       : {fire}")
        ln.append("")

    ln.append("")
    util_str = f"{utilization:.2f}".replace(".", ",")
    cost_str = f"{toplam_maliyet:.3f}".replace(".", ",")
    ln.append(f"{'Utilization':<40}: {util_str}%")
    ln.append(f"{'TOTAL STOCKS COST':<40}:      {cost_str}")
    ln.append("")

    return "\n".join(ln)


# ─────────────────────────────────────────────
#  OPERATÖR KESİM KARTI
#  Çubuklar verimlilik sırasına göre numaralandırılır.
#  Operatör en verimli çubuğu (Op.1) önce keser.
# ─────────────────────────────────────────────
def operator_karti_olustur(tum_sonuclar, stok_boylari, fire_payi, parcalar_data,
                            proje_bilgileri=None, min_fire=0):
    """Operatör dostu kesim kartı üretir.
    Her çubuğa Op.No verilir (verimlilikten yüksekten düşüğe).
    Kesim sırası içinde uzundan kısaya sıralanır.
    min_fire: bu mm altı fire 'hurda', üstü 'kullanılabilir artık'.
    Döner: str (tek metin)
    """
    _log().debug(f"operator_karti: {len(tum_sonuclar)} profil")
    if isinstance(stok_boylari, int):
        _sb = stok_boylari
        stok_boylari = {p: _sb for p in tum_sonuclar}

    proje      = proje_bilgileri or {}
    proje_ismi = proje.get("proje_ismi",     "Proje 1") or "Proje 1"
    firma_ismi = proje.get("firma_ismi",     "") or ""
    hazirlayan = proje.get("hazirlayan",     "") or ""
    zaman      = datetime.now().strftime("%d.%m.%Y  %H:%M")
    A1 = "=" * 100
    A2 = "-" * 100

    ol = []
    ol.append(A1)
    ol.append(f"  {tr('opr_baslik')}")
    ol.append(f"  {tr('rpr_proje'):<10}: {proje_ismi}")
    if firma_ismi:  ol.append(f"  {tr('rpr_firma'):<10}: {firma_ismi}")
    if hazirlayan:  ol.append(f"  {tr('rpr_hazirlayan'):<10}: {hazirlayan}")
    ol.append(f"  {tr('rpr_tarih'):<10}: {zaman}")
    ol.append(f"  {tr('rpr_testere_payi')}: {fire_payi} mm"
              + (f"   |   {tr('rpr_min_kullanilabilir_fire')}: {min_fire} mm" if min_fire > 0 else ""))
    ol.append(f"  {tr('opr_not')}")
    ol.append(A1)

    genel_op_no = 0   # tum profillerde global op numarasi

    for profil, sonuc in tum_sonuclar.items():
        # Kaliteye gore grupla, sonra verimlilige gore sirala (en yuksek = Op.1)
        kal_gruplari = defaultdict(list)
        for s in sonuc:
            kal_gruplari[s.get("kalite", "S235JR")].append(s)

        for kalite, cubuklar in sorted(kal_gruplari.items()):
            # Verimlilikten yuksege sirala
            siralı = sorted(cubuklar, key=lambda x: -x["verimlilik"])
            tc  = len(siralı)
            ov  = round(sum(s["verimlilik"] for s in siralı) / tc, 1)
            tf  = sum(s["fire"] for s in siralı)
            if min_fire > 0:
                f_artik = sum(s["fire"] for s in siralı if s["fire"] >= min_fire)
                f_hurda = sum(s["fire"] for s in siralı if s["fire"] <  min_fire)

            ol.append("")
            ol.append(f"  {tr('rpr_profil')}: {profil}   /   {tr('rpr_col_kalite')}: {kalite}")
            ol.append(f"  {tr('rpr_col_adet')}: {tc}   |   {tr('rpr_ort_verimlilik')}: %{ov}   |   "
                      f"{tr('rpr_toplam_fire')}: {tf} mm")
            if min_fire > 0:
                ol.append(f"  {tr('rpr_kullanilabilir_artik')}: {f_artik} mm   |   "
                          f"{tr('rpr_hurda_fire')}: {f_hurda} mm")
            ol.append(A2)
            ol.append(f"  {'OP':<5} {tr('rpr_cubuk').upper():<7} {tr('rpr_col_stok_boyu'):<8} {tr('rpr_col_verim'):<8} "
                      f"{tr('rpr_col_fire'):>7}  {tr('rpr_col_fire_turu'):<16}  {tr('opr_kesim_sirasi')}")
            ol.append(A2)

            for cubuk in siralı:
                genel_op_no += 1
                fire_mm = cubuk["fire"]
                if min_fire > 0 and fire_mm < min_fire:
                    fire_etiketi = f"{tr('rpr_hurda')} (<{min_fire}mm)"
                elif fire_mm == 0:
                    fire_etiketi = tr("opr_tam")
                else:
                    fire_etiketi = tr("rpr_artik")

                # Kesimler: uzundan kisaya
                kesimler_sirali = sorted(cubuk["kesimler"], key=lambda x: -kesim_uzunluk(x))
                
                # Poz -> Açıklama haritası (Bu profil için)
                ac_map = {}
                for p in parcalar_data:
                    if p.get("cinsi") == profil:
                        ac_map[str(p.get("poz", ""))] = p.get("aciklama", "")

                parts_str = []
                for item in kesimler_sirali:
                    u = kesim_uzunluk(item)
                    pz = kesim_poz(item)
                    ac = kesim_aciklama(item) or ac_map.get(str(pz), "")
                    s = f"{u}mm ({pz})"
                    if ac: s += f" [{ac}]"
                    parts_str.append(s)
                kesim_str = "  >  ".join(parts_str)
                ol.append(
                    f"  {genel_op_no:<5} {cubuk.get('cubuk_no', '?'):<7} "
                    f"{cubuk.get('stok_boyu', '?'):<8} "
                    f"%{cubuk['verimlilik']:<7} "
                    f"{fire_mm:>7}  {fire_etiketi:<16}  {kesim_str}"
                )

            ol.append(A2)
            ol.append(f"  {tr('opr_profil_ozet')}: {tc} {tr('rpr_cubuk')} — {genel_op_no - tc + 1}. "
                      f"Op – {genel_op_no}. Op")
            ol.append("")

    # Genel özet
    tum_cubuklar = [s for v in tum_sonuclar.values() for s in v]
    tc_toplam = len(tum_cubuklar)
    tf_toplam = sum(s["fire"] for s in tum_cubuklar)
    tmm       = sum(s.get("stok_boyu", 0) for s in tum_cubuklar)
    fire_oran = round(tf_toplam / tmm * 100, 2) if tmm else 0.0
    ol.append(A1)
    ol.append(f"  {tr('opr_genel_ozet')}: {tr('rpr_toplam_cubuk')} {tc_toplam} — {tf_toplam} mm {tr('rpr_fire')} — "
              f"%{fire_oran} {tr('rpr_toplam_fire_orani').lower()}")
    if min_fire > 0:
        f_artik_toplam = sum(s["fire"] for s in tum_cubuklar if s["fire"] >= min_fire)
        f_hurda_toplam = sum(s["fire"] for s in tum_cubuklar if s["fire"] <  min_fire)
        ol.append(f"  {tr('rpr_kullanilabilir_artik')}: {f_artik_toplam} mm   |   "
                  f"{tr('rpr_hurda_fire')}: {f_hurda_toplam} mm   ({tr('rpr_min_esik')}: {min_fire} mm)")
    ol.append(A1)
    return "\n".join(ol)


# ─────────────────────────────────────────────
#  BİRLEŞİK KESİM RAPORU
#  Stok + Parça listesi + Gruplu operatör bloklarından oluşan tek .txt çıktısı.
#  Tekrarlı kesimler gruplandırılır (OP.1–3 gibi), maliyet bilgisi yok.
# ─────────────────────────────────────────────

def birlesik_rapor_profil(profil, sonuc_listesi, parcalar_data,
                          stok_data, fire_payi, proje_bilgileri=None, min_fire=0):
    """Stok + Parça + Gruplu Operatör Kesim bloklarını tek dosyada birleştirir.
    Döner: str"""
    _log().debug(f"birlesik_rapor: {profil}, {len(sonuc_listesi)} çubuk")

    SEP1 = "=" * 77
    SEP2 = "-" * 77

    proje      = proje_bilgileri or {}
    proje_ismi = proje.get("proje_ismi", "Proje 1") or "Proje 1"
    firma_ismi = proje.get("firma_ismi", "") or ""
    hazirlayan = proje.get("hazirlayan", "") or ""
    zaman      = datetime.now().strftime("%d.%m.%Y  %H:%M")

    # ── Stok verileri (etiketsiz, maliyetsiz)
    stok_boylar = {}
    for s in (stok_data or []):
        if s.get("cinsi") != profil:
            continue
        sb  = s.get("stok_boyu", 6000)
        qty = s.get("adet", 0)
        if sb not in stok_boylar:
            stok_boylar[sb] = {"qty": qty}
        else:
            stok_boylar[sb]["qty"] += qty

    used_by_sb = defaultdict(int)
    for s in sonuc_listesi:
        used_by_sb[s.get("stok_boyu", 6000)] += 1
    for sb, used in used_by_sb.items():
        if sb not in stok_boylar:
            stok_boylar[sb] = {"qty": used}

    labels = {sb: chr(ord("A") + i) for i, sb in enumerate(sorted(stok_boylar))}

    # ── Parça listesi
    profil_parcalar = sorted(
        [p for p in parcalar_data if p.get("cinsi") == profil],
        key=lambda x: -x.get("uzunluk", 0)
    )

    # ── İstatistikler
    toplam_cubuk = len(sonuc_listesi)
    toplam_fire  = sum(s["fire"] for s in sonuc_listesi)
    tmm          = sum(s.get("stok_boyu", 0) for s in sonuc_listesi)
    fire_oran    = round(toplam_fire / tmm * 100, 2) if tmm else 0.0
    ort_verim    = round(sum(s["verimlilik"] for s in sonuc_listesi) / toplam_cubuk, 1) if toplam_cubuk else 0.0
    if min_fire > 0:
        f_artik = sum(s["fire"] for s in sonuc_listesi if s["fire"] >= min_fire)
        f_hurda = sum(s["fire"] for s in sonuc_listesi if s["fire"] <  min_fire)

    # ── Gruplama: aynı (stok_boyu, kesim_kombinasyonu) → bir blok
    gruplar = defaultdict(list)
    for s in sonuc_listesi:
        anahtar = (
            s.get("stok_boyu", 6000),
            tuple(sorted(s.get("kesimler", []), key=lambda x: -kesim_uzunluk(x)))
        )
        gruplar[anahtar].append(s)
    # Verimlilikten yükseğe sırala (OP.1 en verimli)
    sorted_groups = sorted(
        gruplar.items(),
        key=lambda kv: -kv[1][0].get("verimlilik", 0)
    )

    ln = []

    # ── Başlık
    ln.append(SEP1)
    ln.append(f"  {profil}  —  {tr('opr_kesim_raporu')}")
    baslik2 = f"  {tr('rpr_proje')}: {proje_ismi}"
    if firma_ismi: baslik2 += f"  |  {firma_ismi}"
    if hazirlayan: baslik2 += f"  |  {tr('rpr_hazirlayan')}: {hazirlayan}"
    baslik2 += f"  |  {zaman}"
    ln.append(baslik2)
    fire_satiri = f"  {tr('rpr_testere_payi')}: {fire_payi} mm"
    if min_fire > 0:
        fire_satiri += f"  |  {tr('rpr_min_kullanilabilir_fire')}: {min_fire} mm"
    ln.append(fire_satiri)
    ln.append(SEP1)

    # ── Stok Bilgisi
    ln.append("")
    ln.append(f"  {tr('opr_stok_bilgisi')}")
    ln.append(SEP2)
    ln.append(f"  {tr('opr_col_etiket'):<8} {tr('rpr_col_profil'):<18} {tr('opr_col_boy'):<12} {tr('opr_col_mevcut'):<10} {tr('rpr_col_kull'):<13} {tr('opr_col_kalan')}")
    for sb in sorted(stok_boylar):
        lbl  = labels[sb]
        qty  = stok_boylar[sb]["qty"]
        used = used_by_sb.get(sb, 0)
        rest = max(0, qty - used)
        ln.append(f"  {lbl:<8} {profil:<18} {sb:<12} {qty:<10} {used:<13} {rest}")

    # ── Parça Listesi
    ln.append("")
    ln.append(f"  {tr('opr_parca_listesi')}")
    ln.append(SEP2)
    ln.append(f"  {tr('rpr_col_poz_no'):<14} {tr('rpr_col_uzunluk'):<16} {tr('rpr_col_adet'):<10} {tr('rpr_col_kalite'):<12} {tr('tablo_aciklama')}")
    for p in profil_parcalar:
        poz     = str(p.get("poz", ""))
        uzunluk = p.get("uzunluk", 0)
        adet    = p.get("adet", 0)
        kalite  = p.get("kalite", "S235JR")
        acik    = p.get("aciklama", "")
        ln.append(f"  {poz:<14} {uzunluk:<16} {adet:<10} {kalite:<12} {acik}")

    # ── Kesim Sıralaması
    ln.append("")
    ln.append(SEP1)
    ln.append(f"  {tr('opr_kesim_siralamasi')}  ({tr('opr_en_verimli_once')} — {tr('rpr_toplam_cubuk')} {toplam_cubuk}  |  {tr('rpr_ort_verimlilik')}: %{ort_verim})")
    ln.append(SEP1)

    op_no = 1
    for (sb, kesim_tuple), cubuklar in sorted_groups:
        adet    = len(cubuklar)
        fire_mm = cubuklar[0]["fire"]
        verim   = cubuklar[0]["verimlilik"]
        lbl     = labels.get(sb, "A")
        op_son  = op_no + adet - 1

        op_str   = f"OP.{op_no}" if adet == 1 else f"OP.{op_no}\u2013{op_son}"
        adet_str = f"{adet} {tr('rpr_adet').upper()}" if adet > 1 else f"1 {tr('rpr_adet').upper()}"

        if fire_mm == 0:
            fire_etiketi  = tr("opr_tam")
            fire_aciklama = f"\u2190 {tr('opr_fire_yok')}"
        elif min_fire > 0 and fire_mm < min_fire:
            fire_etiketi  = f"{tr('rpr_hurda')} (<{min_fire}mm)"
            fire_aciklama = f"\u2190 {tr('rpr_hurda')} (<{min_fire}mm), {tr('opr_at')}"
        else:
            fire_etiketi  = tr("rpr_artik")
            fire_aciklama = (f"\u2190 {tr('rpr_kullanilabilir_artik')} (\u2265{min_fire}mm), {tr('opr_sakla')}"
                             if min_fire > 0 else f"\u2190 {tr('rpr_artik')}")

        ln.append("")
        ln.append("  " + "\u2550" * 75)
        ln.append(f"  {op_str}  \u2502  {adet_str}  \u2502  {tr('opr_stok')} {lbl} ({sb}mm)  \u2502  {tr('rpr_col_verim')}: %{verim}  \u2502  {tr('rpr_col_fire')}: {fire_mm}mm [{fire_etiketi}]")
        ln.append("  " + "\u2500" * 75)
        ln.append(f"     {tr('rpr_col_poz_no'):<14} {tr('rpr_col_uzunluk'):<16} {tr('rpr_col_adet')}")
        
        poz_grp = {}
        for item in kesim_tuple:
            uz = kesim_uzunluk(item)
            pz = kesim_poz(item)
            ac = kesim_aciklama(item)
            k = (uz, str(pz), ac)
            poz_grp[k] = poz_grp.get(k, 0) + 1
            
        for (uz, pz, ac), cnt in sorted(poz_grp.items(), key=lambda x: -x[0][0]):
            txt = f"     {pz:<14} {uz:<16} {cnt} {tr('rpr_adet').upper()}"
            if ac:
                txt += f"  [{ac}]"
            ln.append(txt)
            
        ln.append(f"     {'':14} {'Fire:':<16} {fire_mm} mm  {fire_aciklama}")

        op_no = op_son + 1

    # ── Özet
    ln.append("")
    ln.append(SEP1)
    ozet = (f"  {tr('rpr_ozet')}: {toplam_cubuk} {tr('rpr_cubuk')}  |  {toplam_fire} mm {tr('rpr_fire')}  |  %{fire_oran} {tr('opr_fire_orani')}")
    if min_fire > 0:
        ozet += (f"\n  {tr('rpr_kullanilabilir_artik')}: {f_artik} mm  |  {tr('rpr_hurda')}: {f_hurda} mm  ({tr('rpr_min_esik')}: {min_fire} mm)")
    ln.append(ozet)
    ln.append(SEP1)

    return "\n".join(ln)
