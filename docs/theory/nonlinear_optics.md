# Nonlinear optical susceptibilities and the Kerr coefficient

## Susceptibilities in SI

In the electric-dipole approximation, a local, instantaneous material
response can be written as an expansion in the real electric field:

$$
P_i = \varepsilon_0\left(
\chi^{(1)}_{ij} E_j
+ \chi^{(2)}_{ijk} E_j E_k
+ \chi^{(3)}_{ijkl} E_j E_k E_l + \cdots
\right).
$$

Repeated Cartesian indices are summed. In a dispersive material each term
couples frequency components. This guide uses the notation
$\chi^{(m)}(-\omega_s;\omega_1,\ldots,\omega_m)$, where the output
frequency is $\omega_s=\sum_a \omega_a$. A negative input frequency
corresponds to a conjugated field component. Keep the frequency and tensor
index paired when permuting inputs. The SI units are dimensionless for
$\chi^{(1)}$, $\mathrm{m/V}$ for $\chi^{(2)}$, and
$\mathrm{m^2/V^2}$ for $\chi^{(3)}$.
[Review of nonlinear optical response](https://reshef.ca/wp-content/uploads/2021/09/Handbook-of-Laser-Technology-and-Applications-%E2%80%94-Nonlinear-optics.pdf)

## Second order and contracted d coefficients

Second-harmonic generation uses $\chi^{(2)}(-2\omega;\omega,\omega)$.
Sum- and difference-frequency generation use two input frequencies, and
optical rectification gives a zero-frequency output. Bulk electric-dipole
$\chi^{(2)}$ vanishes in a centrosymmetric medium because inversion changes
the sign of $P$ and $E$ while leaving the quadratic field product invariant.

Use $d_{ijk}=\chi^{(2)}_{ijk}/2$. For degenerate inputs the last two indices
are symmetric. The contracted matrix $d_{iJ}$ has columns
$J=(xx,yy,zz,yz,zx,xy)$. It acts on the quadratic field vector
$(E_x^2,E_y^2,E_z^2,2E_y E_z,2E_z E_x,2E_x E_y)$.
With peak phasors defined by $E(t)=\operatorname{Re}(E_\omega e^{-i\omega t})$,
the second-harmonic polarization phasor is $\varepsilon_0$ times that matrix
product evaluated with $E_\omega$. The factors of two on the off-diagonal
products account for both index orders. The reported $d_{\rm eff}$ is the
projection onto the interacting polarization vectors in the chosen crystal
geometry. State the frequency process, axes and contraction convention when
using published $d$ values in pm/V.
[SHG and the contracted tensor](https://elib.uni-stuttgart.de/server/api/core/bitstreams/3f348ddc-9a72-4c02-ac26-969c50200894/content#page=13)

The Pockels coefficient $r$ describes the change in optical impermeability
$B=\varepsilon_r^{-1}$ caused by an applied field,
$\Delta B_{ij}=r_{ijk}E_k^{\rm bias}$. Its optical and bias frequencies
differ from those of SHG. In piezoelectric crystals an unclamped sample can
also change strain under bias. The strain-optic coefficient $p$ specifies
$\Delta B_{ij}=p_{ijkl}S_{kl}$ at fixed electric field for the convention
used by the lithium niobate record.
[Weis and Gaylord, sections 3.6 and 3.8](https://doi.org/10.1007/BF00614817)

## Third order and the nonlinear refractive index

Third order drives third-harmonic generation, four-wave mixing and the
intensity-dependent index. The degenerate self-action process uses
$\chi^{(3)}(-\omega;\omega,\omega,-\omega)$, distinct from the tensor
evaluated for generation at $3\omega$.

For a monochromatic plane wave in a transparent, nonmagnetic medium, take
$n_0$ real and let $\chi_{\rm eff}^{(3)}$ be the co-polarized tensor
projection for degenerate self-action. With the peak phasor convention above,
the fundamental third-order polarization phasor is
$(3/4)\varepsilon_0\chi_{\rm eff}^{(3)}|E_\omega|^2E_\omega$.
For a weak perturbation, $\Delta(n^2)\simeq 2n_0\Delta n$. Substituting
$I=n_0\varepsilon_0 c|E_\omega|^2/2$ gives

$$
n=n_0+n_2 I,\qquad
n_2=\frac{3\operatorname{Re}\chi_{\rm eff}^{(3)}}{4n_0^2\varepsilon_0 c}.
$$

The intensity in this expression is in $\mathrm{W/m^2}$ and $n_2$ is in
$\mathrm{m^2/W}$. The imaginary part of the effective susceptibility
contributes to nonlinear absorption. The formula assumes weak loss and a
specified frequency and polarization. Strong absorption and effective index
changes from heating or free carriers require response models suited to
those mechanisms. When comparing reported $n_2$ values, check the
wavelength, pulse duration, polarization, and whether the measurement
isolates the electronic Kerr response.
[Conversion in absorbing media](https://hajim.rochester.edu/optics/sites/boyd/assets/pdf/publications/Boyd_OC_14.pdf#page=5)

XMDM tabulates Kerr $n_2$ records under `nlo`. When an imported source leaves
the value unit unspecified, the catalog reports a null value unit. The
numeric values alone are insufficient for conversion to $\chi^{(3)}$.
