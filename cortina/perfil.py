"""Perfil de solo do projeto: camadas horizontais, NA atrás da cortina e rebaixado no lado escavado.

Profundidade z positiva para baixo a partir do terreno atrás da cortina (topo da cortina).
Tensões em kPa. Abaixo do NA usa o peso submerso (γsat − γw).
"""
from __future__ import annotations

import math

from . import terreno as T
from .entrada import GAMMA_W

DZ = 0.01


class Perfil:
    def __init__(self, p, q=None):
        self.p = p
        self.camadas = []
        z = 0.0
        for i, cm in enumerate(p["camadas"]):
            d = dict(cm)
            d["i"] = i
            d["gamma_sat"] = cm["gamma_sat"]
            d["z_topo"], d["z_base"] = z, z + cm["espessura"]
            z += cm["espessura"]
            self.camadas.append(d)
        self.camadas[-1]["z_base"] = 1e9          # a última camada vai até o fundo
        self.H = p["H"]
        self.zw = p["zw"]
        self.zwe = max(p["zw"], p["H"])           # lado escavado: rebaixado até o fundo
        self.q = p["q"] if q is None else q
        self.k_min = float(p.get("sigma_a_min", 0.20) or 0.0)   # σ'a,min = k_min · σ'v (como no GEO5)
        self._sv_cache = {}
        self._terreno()

    # ------------------------------------------------------------ terreno atrás da cortina
    def _terreno(self):
        """ω equivalente do terreno atrás da cortina para o empuxo ativo de Rankine: inclinação média entre o topo da
        cortina e a largura da cunha ativa B = H · tan(45° − φ̄'/2), com φ̄' a média ponderada até H. Terreno que
        desce atrás da cortina: ω = 0 (a favor da segurança)."""
        p, H = self.p, self.H
        acum, z = 0.0, 0.0
        for c in self.camadas:
            e = max(min(c["z_base"], H) - z, 0.0)
            acum += c["phi"] * e
            z += e
            if z >= H - 1e-9:
                break
        self.phi_med = acum / H if H > 0 else self.camadas[0]["phi"]
        self.B_cunha = H * math.tan(math.radians(45 - self.phi_med / 2))
        self.tipo_terreno = T.tipo_de(p)
        om, yB = T.omega_equivalente(p, 0.0, self.B_cunha)
        self.y_B = yB
        self.omega_eq = max(om, 0.0) if self.tipo_terreno != T.HORIZONTAL else 0.0
        self.terreno_txt = T.descricao(p)
        # conferência por cunhas de tentativa com o terreno real (degrau, subida e descida, talude íngreme): se a cunha
        # der empuxo maior que o Rankine com ω equivalente, o K_a atrás é multiplicado pela razão (a favor da segurança)
        self.fator_cunha, self.cunha = 1.0, None
        if self.tipo_terreno != T.HORIZONTAL:
            acum, z = 0.0, 0.0
            for c in self.camadas:
                e = max(min(c["z_base"], H) - z, 0.0)
                acum += c["gamma"] * e
                z += e
                if z >= H - 1e-9:
                    break
            self.gamma_med = acum / H
            Pc, th = T.cunha_ativa(p, H, self.phi_med, self.gamma_med)
            ka_r = self._ka_rankine(self.phi_med)
            Pr = 0.5 * ka_r * self.gamma_med * H * H
            self.cunha = {"P_cunha": Pc, "theta": th, "P_rankine": Pr, "Ka_rankine": ka_r}
            if Pc > Pr * 1.0001:
                self.fator_cunha = Pc / Pr

    def Ka_atras(self, phi):
        """K_a horizontal atrás da cortina. Terreno horizontal: tan²(45° − φ'/2). Terreno inclinado (ω equivalente):
        Rankine com terreno inclinado, K_a(ω) = cos ω (cos ω − √(cos²ω − cos²φ')) / (cos ω + √(cos²ω − cos²φ')), com o
        empuxo paralelo ao terreno; a componente horizontal é K_a(ω) · cos ω. Se ω ≥ φ', usa o limite ω = φ'."""
        return self._ka_rankine(phi) * getattr(self, "fator_cunha", 1.0)

    def _ka_rankine(self, phi):
        om = min(self.omega_eq, phi)
        if om <= 1e-9:
            return self.K(phi)[0]
        w, f = math.radians(om), math.radians(phi)
        r = math.sqrt(max(math.cos(w) ** 2 - math.cos(f) ** 2, 0.0))
        return math.cos(w) * (math.cos(w) - r) / (math.cos(w) + r) * math.cos(w)

    # ------------------------------------------------------------ camadas
    def mat(self, z):
        for c in self.camadas:
            if z < c["z_base"] - 1e-9:
                return c
        return self.camadas[-1]

    def chave(self, z):
        return self.mat(z)["i"]

    def gam(self, z, lado="atras"):
        m = self.mat(z)
        zw = self.zw if lado == "atras" else self.zwe
        return m["gamma_sat"] - GAMMA_W if z > zw else m["gamma"]

    def sv(self, z):
        """σ'_v atrás da cortina na profundidade z, com a sobrecarga."""
        k = round(z, 2)
        if k not in self._sv_cache:
            self._sv_cache[k] = self.q + self.sv_integral(0.0, k)
        return self._sv_cache[k]

    def sv_integral(self, z0, z, lado="atras"):
        cortes = sorted({z0, z} | {c["z_base"] for c in self.camadas if z0 < c["z_base"] < z}
                        | ({self.zw} if z0 < self.zw < z and lado == "atras" else set())
                        | ({self.zwe} if z0 < self.zwe < z and lado != "atras" else set()))
        return sum(self.gam((a + b) / 2, lado) * (b - a) for a, b in zip(cortes[:-1], cortes[1:]))

    def u_atras(self, z):
        return GAMMA_W * max(z - self.zw, 0.0)

    def u_frente(self, z):
        return GAMMA_W * max(z - self.zwe, 0.0) if z >= self.H else 0.0

    @staticmethod
    def K(phi):
        ka = math.tan(math.radians(45 - phi / 2)) ** 2
        return ka, 1 / ka

    def sigma_a(self, z):
        m = self.mat(z + 1e-9)
        ka = self.Ka_atras(m["phi"])
        return self.ativo(ka, self.sv(z), m["c"])

    def ativo(self, ka, sv, c):
        """σ'a = máx(Ka·σ'v − 2c'√Ka; 0), nunca menor que k_min·σ'v (σ'v já com a sobrecarga). Todas as contas de
        empuxo ativo atrás da cortina (ficha, momento, método da viga sobre apoio elástico e memória) usam esta função."""
        return max(max(ka * sv - 2 * c * math.sqrt(ka), 0.0), self.k_min * sv)

    def sigma_p(self, z):
        """Passivo bruto (sem FS) na frente da cortina, abaixo do fundo."""
        if z < self.H - 1e-9:
            return 0.0
        m = self.mat(z + 1e-9)
        _, kp = self.K(m["phi"])
        return kp * self.sv_integral(self.H, z, "frente") + 2 * m["c"] * math.sqrt(kp)

    def tabela(self, zmax):
        """Listas z, σ'a (atrás), σ'p bruto (frente, abaixo de H) e empuxo d'água líquido (atrás − frente)."""
        zs, sa, sp, uw = [], [], [], []
        sv, svp, z = 0.0, 0.0, 0.0
        while z <= zmax + 1e-9:
            m = self.mat(z + 1e-9)
            ka, kp = self.K(m["phi"])
            zs.append(z)
            ka_t = self.Ka_atras(m["phi"])
            sa.append(self.ativo(ka_t, self.q + sv, m["c"]))
            sp.append(kp * svp + 2 * m["c"] * math.sqrt(kp) if z >= self.H - 1e-9 else 0.0)
            uw.append(self.u_atras(z) - self.u_frente(z))
            sv += self.gam(z + DZ / 2) * DZ
            if z >= self.H - 1e-9:
                svp += self.gam(z + DZ / 2, "frente") * DZ
            z = round(z + DZ, 6)
        return zs, sa, sp, uw
