# Modelagem do CSBL

> Detalhes que antes ficavam no README. Visão geral no [README](../README.md); mapa das pastas em [ESTRUTURA.md](ESTRUTURA.md).

## Modelagem (artigo)

### Drone — cinemática 2D em espaço de estados

Estado `x = [px, py, vx, vy]ᵀ`, entrada `u = [ax, ay]ᵀ`, `Δt = 0,1 s` (10 Hz), altitude constante.

```
x(k+1) = A·x(k) + B·u(k) + w(k)

A = | 1 0 Δt 0  |        B = | Δt²/2   0    |
    | 0 1 0  Δt |            | 0     Δt²/2  |
    | 0 0 1  0  |            | Δt      0    |
    | 0 0 0  1  |            | 0       Δt   |
```

Trajetória de teste: `u(t) = [0,5·sin(0,2t); 0,3·cos(0,15t)]` m/s², `x0 = [0; 0; 5; 2]`, 60 s.

### Sensores

| Sensor | Modelo | Parâmetros |
|---|---|---|
| IMU (acelerômetro) | `aₘ = a + bₐ + nₐ` | `bₐ = [0,03; −0,02]` m/s², `σₐ = 0,05` m/s², 10 Hz |
| GNSS | `z = H·x + v` | `σ = 2` m, 10 Hz, **indisponível de 20 s a 45 s** |
| Visual (posição) | `z_v = H·x + v_v` (+ outlier) | `σ = 3` m, 1 Hz, 10% de outliers de ±30 m |

`H = [I₂ 0]` seleciona a posição. Viés constante não compensado gera erro quadrático:
`eₚ(t) = ½·bₐ·t²` → 6 m em 20 s para `bₐ = 0,03`.

### Filtro de Kalman de 6 estados (viés no estado)

Estado aumentado `x = [px, py, vx, vy, bx, by]ᵀ`. A IMU é usada como entrada já descontando o viés estimado:

```
F = | A  −B |     G = | B |     Q = blkdiag(B·Bᵀ·σₐ², σ_b²·Δt·I₂),  σ_b = 1e−4
    | 0   I |         | 0 |

Predição:  x̂⁻ = F·x̂ + G·aₘ          P⁻ = F·P·Fᵀ + Q
Correção:  K = P⁻Hᵀ(HP⁻Hᵀ + R)⁻¹     x̂ = x̂⁻ + K(z − Hx̂⁻)     P = (I − KH)P⁻
R_GNSS = 4·I,  R_visual = 9·I,  P0 = diag(4, 4, 1, 1, 0,01, 0,01)
```

**Gating:** rejeita a medição visual se `yᵀS⁻¹y > 9,21` (χ² com 2 g.l., 99%), com `y = z − Hx̂⁻` e `S = HP⁻Hᵀ + R`.

### CSBL — crença em grade, conjunto conformal e abstenção

O mapa é dividido em células `c` de lado δ. A crença `bₖ(c)` é uma distribuição discreta sobre o mapa.

1. **Predição (movimento relativo / VIO):** `b̄ₖ = deslocar(bₖ₋₁, Δₖ) ∗ N(0, Σₖ)`, deslocamento seguido de borramento gaussiano. Preserva múltiplos modos.
2. **Verossimilhança cross-view:** `ℓₖ(c) = ε + exp(sₖ(c)/τ)`, em que `sₖ(c)` é a similaridade entre a imagem da câmera e o recorte do satélite em `c`, e `ε > 0` impede que um falso match zere a posição verdadeira.
3. **Atualização bayesiana:** `bₖ(c) ∝ ℓₖ(c)·b̄ₖ(c)`.
4. **Conjunto calibrado:** `Cₖ` = menor conjunto de células de maior crença com massa ≥ `q̂ₖ`.
   - **Calibração:** em `n` trajetórias independentes, o escore é `sₖ = Σ_{c: bₖ(c) ≥ bₖ(c*)} bₖ(c)`, ou seja, a massa necessária para incluir a célula verdadeira.
   - **Quantil:** `q̂ₖ = quantil(s, ⌈(n+1)(1−α)⌉/n)`, calculado por instante `k`.
   - **Garantia:** `P(c* ∈ Cₖ) ≥ 1 − α` sobre trajetórias da mesma distribuição.
5. **Decisão:** raio `ρₖ = max_{c∈Cₖ} ‖c − ĉₖ‖`. **Compromete-se** com `ĉₖ = argmax bₖ` se `ρₖ ≤ r`. Caso contrário, **abstém-se** e devolve o conjunto `Cₖ`.

Quando a crença é unimodal e gaussiana, o CSBL se reduz ao filtro de Kalman.

### Cenário do Experimento 2 (sintético)

- **Mapa e trajetórias:** mapa de 1 km × 1 km em grade de 10 m. Trajetórias de 60 s a 10 m/s, com início sorteado em uma das duas regiões gêmeas.
- **Regiões gêmeas:** duas regiões de raio 150 m com aparência idêntica, centradas em (250, 300) e (750, 700).
- **Verossimilhança:** gaussiana com σ = 25 m. Nas regiões gêmeas, há um segundo pico com intensidade `TWIN` na região equivalente. 15% de falsos matches.
- **Odometria e crença inicial:** odometria com ruído de 3 m por passo. Crença inicial **uniforme** (relocalização global).
- **Calibração e teste:** 100 trajetórias de calibração e 200 de teste, com α = 0,10 e r = 30 m.

### Métricas

`RMSE = √(Σ eₖ²/N)` · **falso compromisso** `FC = Σ 1[compromissoₖ ∧ eₖ > r]/N` ·
**cobertura** `Σ 1[pₖ ∈ Cₖ]/N` · **disponibilidade** `Σ 1[compromissoₖ]/N` ·
**tempo de desambiguação** = primeiro instante com compromisso correto.

## Parâmetros dos experimentos do artigo

| Símbolo | Valor | Onde |
|---|---|---|
| Δt | 0,1 s | `artigos/disciplina/exp1_kalman.py` |
| janela sem GNSS | 20 s – 45 s | `artigos/disciplina/exp1_kalman.py` (`out`) |
| bₐ, σₐ | [0,03; −0,02], 0,05 | `artigos/disciplina/exp1_kalman.py` |
| σ_GNSS, σ_visual | 2 m, 3 m | `artigos/disciplina/exp1_kalman.py` (`sg`, `sv`) |
| limiar de gating | 9,21 (χ²₂, 99%) | `artigos/disciplina/exp1_kalman.py` |
| célula da grade δ | 10 m | `artigos/disciplina/csbl.py` (`cell`) |
| ε, σ_obs, falsos matches | 0,02, 25 m, 15% | `artigos/disciplina/csbl.py` |
| α, r | 0,10, 30 m | `artigos/disciplina/csbl.py` (`ALPHA`, `R_COMMIT`) |

## Referências citadas no artigo da disciplina

As referências verificadas, com dados completos, estão no artigo IEEE (`artigos/ieee/csbl_ieee.tex`). Os itens abaixo vieram do artigo da disciplina e **ainda precisam ter os dados bibliográficos conferidos**.

- **Estimação:** Kalman (1960); Thrun, Burgard e Fox (2005), filtro de Bayes em grade.
- **Conformal Prediction:** Angelopoulos e Bates (2021); Gibbs e Candès (2021); Su, Zhou e Luo (2024); Silva, Bernardino e Cruz (2026).
- **Localização de UAV:** Shpagin e Panchenko (2026), NaviLoc; Su et al. (2026), CPFL; Li et al. (2025), GeoVINS; Xu et al. (2024), UAV-VisLoc.
