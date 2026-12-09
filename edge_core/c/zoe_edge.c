/* Nuclide Research - Zero-Heap C99 Bare-Metal Edge Core Implementation.
 *
 * Strictly zero malloc/calloc/realloc calls across all public entrypoints.
 * Compile shared library:
 *   gcc -O3 -std=c99 -Wall -Wextra -fPIC -shared zoe_edge.c -lm -o libzoe_edge.so
 */

#include "zoe_edge.h"

#include <float.h>
#include <math.h>

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

static double clamp01(double t) {
    if (t < 0.0) return 0.0;
    if (t > 1.0) return 1.0;
    return t;
}

double zoe_scalar_fsum_f64(const double *vals, size_t n) {
    if (!vals || n == 0) return 0.0;
    double sum = 0.0;
    double c = 0.0;
    for (size_t i = 0; i < n; ++i) {
        double x = vals[i];
        double t = sum + x;
        if (fabs(sum) >= fabs(x)) {
            c += (sum - t) + x;
        } else {
            c += (x - t) + sum;
        }
        sum = t;
    }
    return sum + c;
}

/* W. J. Cody (1969) rational Chebyshev approximation for erf(x), IEEE-754 f64. */
double zoe_scalar_erf_f64(double x) {
    static const double a[5] = {
        3.16112374387056560e00,
        1.13864154151050156e02,
        3.77485237685302021e02,
        3.20937758913846947e03,
        1.85777706184603153e-1
    };
    static const double b[4] = {
        2.36012909523441209e01,
        2.44024637934444173e02,
        1.28261652607737228e03,
        2.84423683343917062e03
    };
    static const double c[9] = {
        5.64188496988670089e-1,
        8.88314979438837594e00,
        6.61191906371416295e01,
        2.98635138197400131e02,
        8.81952221241769090e02,
        1.71204761263407058e03,
        2.05107837782607147e03,
        1.23033935479799725e03,
        2.15311535474403846e-8
    };
    static const double d[8] = {
        1.57449261107098347e01,
        1.17693950891312499e02,
        5.37181101862009858e02,
        1.62138957456669019e03,
        3.29079923573345963e03,
        4.36261909014324716e03,
        3.43936767414372164e03,
        1.23033935480374942e03
    };
    static const double p_coef[6] = {
        3.05326634961232344e-1,
        3.60344899949804439e-1,
        1.25781726111229246e-1,
        1.60837851487422766e-2,
        6.58749161529837803e-4,
        1.63153871373020978e-2
    };
    static const double q_coef[5] = {
        2.56852019228982242e00,
        1.87295284992346047e00,
        5.27905102951428412e-1,
        6.05183413124413191e-2,
        2.33520497626869185e-3
    };

    if (isnan(x)) return x;
    double y = fabs(x);
    double sign = (x < 0.0) ? -1.0 : 1.0;

    if (y <= 0.46875) {
        double ysq = (y > 1.11e-16) ? (y * y) : 0.0;
        double xnum = a[4] * ysq;
        double xden = ysq;
        for (int i = 0; i < 3; ++i) {
            xnum = (xnum + a[i]) * ysq;
            xden = (xden + b[i]) * ysq;
        }
        return x * (xnum + a[3]) / (xden + b[3]);
    }

    if (y <= 4.0) {
        double xnum = c[8] * y;
        double xden = y;
        for (int i = 0; i < 7; ++i) {
            xnum = (xnum + c[i]) * y;
            xden = (xden + d[i]) * y;
        }
        double erfc_val = (xnum + c[7]) / (xden + d[7]);
        double ysq = floor(y * 16.0) / 16.0;
        double del = (y - ysq) * (y + ysq);
        erfc_val = exp(-ysq * ysq) * exp(-del) * erfc_val;
        return sign * (1.0 - erfc_val);
    }

    if (y >= 26.543) {
        return sign;
    }

    double ysq = 1.0 / (y * y);
    double xnum = p_coef[5] * ysq;
    double xden = ysq;
    for (int i = 0; i < 4; ++i) {
        xnum = (xnum + p_coef[i]) * ysq;
        xden = (xden + q_coef[i]) * ysq;
    }
    double res = ysq * (xnum + p_coef[4]) / (xden + q_coef[4]);
    res = (0.56418958354775628695 - res) / y;
    double ytrunc = floor(y * 16.0) / 16.0;
    double del = (y - ytrunc) * (y + ytrunc);
    double erfc_val = exp(-ytrunc * ytrunc) * exp(-del) * res;
    return sign * (1.0 - erfc_val);
}

static double gauss_cdf_antideriv(double u, double mu, double sigma) {
    double z = (u - mu) / sigma;
    double inv_sqrt2 = 0.70710678118654752440;
    double inv_sqrt2pi = 0.39894228040143267794;
    double cdf = 0.5 * (1.0 + zoe_scalar_erf_f64(z * inv_sqrt2));
    double pdf = exp(-0.5 * z * z) * inv_sqrt2pi;
    return (u - mu) * cdf + sigma * pdf;
}

double zoe_scalar_edge_lens_f64(double t, int32_t lens_id) {
    double u = clamp01(t);
    switch (lens_id) {
        case ZOE_SCALAR_LENS_UNIFORM:
            return u;
        case ZOE_SCALAR_LENS_EARLY: {
            double g0 = gauss_cdf_antideriv(0.0, 0.70, 0.10);
            double g1 = gauss_cdf_antideriv(1.0, 0.70, 0.10);
            return (gauss_cdf_antideriv(u, 0.70, 0.10) - g0) / (g1 - g0);
        }
        case ZOE_SCALAR_LENS_LUXURY: {
            double v = (u > 0.50) ? ((u - 0.50) / 0.50) : 0.0;
            return pow(v, 2.75);
        }
        case ZOE_SCALAR_LENS_LATE: {
            double g0 = gauss_cdf_antideriv(0.0, 0.85, 0.10);
            double g1 = gauss_cdf_antideriv(1.0, 0.85, 0.10);
            return (gauss_cdf_antideriv(u, 0.85, 0.10) - g0) / (g1 - g0);
        }
        case ZOE_SCALAR_LENS_BANDPASS: {
            if (u <= 0.55) return 0.0;
            double s = (u - 0.55) / 0.30;
            if (s > 1.0) s = 1.0;
            double s3 = s * s * s;
            return 2.0 * s3 - s3 * s;
        }
        default:
            return -1.0;
    }
}

int32_t zoe_scalar_accessible_volume_f64(const double *probs, size_t n, double tau) {
    if (!probs || n == 0 || !isfinite(tau) || tau < 0.0 || tau > 1.0) {
        return -1;
    }
    int32_t count = 0;
    for (size_t i = 0; i < n; ++i) {
        if (probs[i] > tau) {
            ++count;
        }
    }
    return count;
}

/* Zero-heap iterative heapsort descending on stack buffer. */
static void sort_desc_f64(double *arr, size_t n) {
    if (n < 2) return;
    /* Build min-heap so extracting smallest to end produces descending order. */
    for (size_t start = n / 2; start > 0; --start) {
        size_t root = start - 1;
        while (2 * root + 1 < n) {
            size_t child = 2 * root + 1;
            size_t swap_idx = root;
            if (arr[swap_idx] > arr[child]) swap_idx = child;
            if (child + 1 < n && arr[swap_idx] > arr[child + 1]) swap_idx = child + 1;
            if (swap_idx == root) break;
            double tmp = arr[root];
            arr[root] = arr[swap_idx];
            arr[swap_idx] = tmp;
            root = swap_idx;
        }
    }
    for (size_t end = n - 1; end > 0; --end) {
        double tmp = arr[end];
        arr[end] = arr[0];
        arr[0] = tmp;
        size_t root = 0;
        while (2 * root + 1 < end) {
            size_t child = 2 * root + 1;
            size_t swap_idx = root;
            if (arr[swap_idx] > arr[child]) swap_idx = child;
            if (child + 1 < end && arr[swap_idx] > arr[child + 1]) swap_idx = child + 1;
            if (swap_idx == root) break;
            double t2 = arr[root];
            arr[root] = arr[swap_idx];
            arr[swap_idx] = t2;
            root = swap_idx;
        }
    }
}

double zoe_scalar_kloster_knot_f64(const double *probs, size_t n, int32_t lens_id) {
    if (!probs || n == 0 || n > AUTOCON_MAX_SCORES || lens_id < 0 || lens_id > 4) {
        return -1.0;
    }
    double sorted[AUTOCON_MAX_SCORES];
    double terms[AUTOCON_MAX_SCORES];
    for (size_t i = 0; i < n; ++i) {
        sorted[i] = probs[i];
    }
    sort_desc_f64(sorted, n);

    double prev_phi = zoe_scalar_edge_lens_f64(sorted[0], lens_id);
    for (size_t j = 0; j < n; ++j) {
        double next_val = (j + 1 < n) ? sorted[j + 1] : 0.0;
        double next_phi = (j + 1 < n) ? zoe_scalar_edge_lens_f64(next_val, lens_id) : 0.0;
        terms[j] = (double)(j + 1) * (prev_phi - next_phi);
        prev_phi = next_phi;
    }
    return zoe_scalar_fsum_f64(terms, n);
}

static void eval_kkt_probs(
    const double *qs,
    size_t n,
    double mu_s,
    double scale,
    double inv_am1,
    double eff_tau_max,
    double *out_probs
) {
    for (size_t i = 0; i < n; ++i) {
        double arg = scale * (qs[i] - mu_s);
        if (arg <= 0.0) {
            out_probs[i] = 0.0;
        } else {
            double val = pow(arg, inv_am1);
            out_probs[i] = (val > eff_tau_max) ? eff_tau_max : val;
        }
    }
}

int32_t zoe_scalar_solve_bandpass_kkt_f64(
    const double *q_scores,
    size_t n,
    double alpha,
    double lam,
    double tau_max,
    double *out_probs,
    double *out_mu_star,
    double *out_kkt_residual
) {
    if (!q_scores || !out_probs || n == 0 || n > AUTOCON_MAX_SCORES) return -1;
    if (!isfinite(alpha) || alpha <= 1.0 || !isfinite(lam) || lam <= 0.0) return -2;
    if (!isfinite(tau_max) || tau_max <= 0.0 || tau_max > 1.0) return -4;
    if ((double)n * tau_max + 1e-12 < 1.0) return -5;

    double q_max = -DBL_MAX;
    double q_min = DBL_MAX;
    for (size_t i = 0; i < n; ++i) {
        if (!isfinite(q_scores[i])) return -3;
        if (q_scores[i] > q_max) q_max = q_scores[i];
        if (q_scores[i] < q_min) q_min = q_scores[i];
    }

    double qs[AUTOCON_MAX_SCORES];
    for (size_t i = 0; i < n; ++i) {
        qs[i] = q_scores[i] - q_max;
    }

    double eff_tau_max = tau_max;
    if (eff_tau_max > 1.0) eff_tau_max = 1.0;

    double am1 = alpha - 1.0;
    double inv_am1 = 1.0 / am1;
    double scale = am1 / (alpha * lam);
    double cap_delta = (alpha * lam / am1) * pow(eff_tau_max, am1);

    double lo = (q_min - q_max) - cap_delta - 1.0;
    double hi = 0.0;
    double mu_s = 0.5 * (lo + hi);
    const double tol = 1e-15;

    eval_kkt_probs(qs, n, mu_s, scale, inv_am1, eff_tau_max, out_probs);
    for (int iter = 0; iter < 100; ++iter) {
        double mid = 0.5 * (lo + hi);
        eval_kkt_probs(qs, n, mid, scale, inv_am1, eff_tau_max, out_probs);
        double s_mid = zoe_scalar_fsum_f64(out_probs, n);
        mu_s = mid;
        if (fabs(s_mid - 1.0) <= tol || mid == lo || mid == hi) {
            break;
        }
        if (s_mid > 1.0) {
            lo = mid;
        } else {
            hi = mid;
        }
    }

    double cand[AUTOCON_MAX_SCORES];
    for (int iter = 0; iter < 14; ++iter) {
        double err = zoe_scalar_fsum_f64(out_probs, n) - 1.0;
        if (fabs(err) <= tol) break;
        double deriv = 0.0;
        int has_interior = 0;
        for (size_t i = 0; i < n; ++i) {
            double pv = out_probs[i];
            if (pv > 0.0 && pv < eff_tau_max) {
                has_interior = 1;
                deriv -= (1.0 / (alpha * lam)) * pow(pv, 2.0 - alpha);
            }
        }
        if (!has_interior || deriv == 0.0) break;
        double next_mu = mu_s - err / deriv;
        eval_kkt_probs(qs, n, next_mu, scale, inv_am1, eff_tau_max, cand);
        double next_err = zoe_scalar_fsum_f64(cand, n) - 1.0;
        if (fabs(next_err) < fabs(err)) {
            mu_s = next_mu;
            for (size_t i = 0; i < n; ++i) out_probs[i] = cand[i];
        } else {
            break;
        }
    }

    double rem_err = 1.0 - zoe_scalar_fsum_f64(out_probs, n);
    if (fabs(rem_err) > 1e-12) {
        size_t tied_count = 0;
        for (size_t i = 0; i < n; ++i) {
            if (fabs(qs[i] - mu_s) <= 1e-12) ++tied_count;
        }
        if (tied_count > 0) {
            double share = rem_err / (double)tied_count;
            for (size_t i = 0; i < n; ++i) {
                if (fabs(qs[i] - mu_s) <= 1e-12) {
                    double v = out_probs[i] + share;
                    if (v < 0.0) v = 0.0;
                    if (v > eff_tau_max) v = eff_tau_max;
                    out_probs[i] = v;
                }
            }
        }
    }

    double kkt_res = 0.0;
    for (size_t i = 0; i < n; ++i) {
        double qv = qs[i];
        double pv = out_probs[i];
        double res = 0.0;
        if (pv <= 0.0) {
            res = qv - mu_s;
            if (res < 0.0) res = 0.0;
        } else if (pv >= eff_tau_max - 1e-14) {
            res = -(qv - mu_s - cap_delta);
            if (res < 0.0) res = 0.0;
        } else {
            res = fabs(qv - mu_s - (alpha * lam / am1) * pow(pv, am1));
        }
        if (res > kkt_res) kkt_res = res;
    }

    if (out_mu_star) *out_mu_star = q_max + mu_s;
    if (out_kkt_residual) *out_kkt_residual = kkt_res;
    return 0;
}

double zoe_scalar_gam1_safety_score_f64(
    double q_seg,
    double succ,
    double elapsed_t,
    double t_ref,
    double c_cf,
    double mtc_m,
    int32_t joint_violation,
    int32_t major_instability,
    double torque_nm,
    double torque_limit_nm,
    double *out_g_safety
) {
    double g_safety = 1.0;
    if (mtc_m <= 0.0) {
        g_safety = 0.0;
    } else {
        if (joint_violation) g_safety *= 0.25;
        if (major_instability) g_safety *= 0.30;
        if (torque_limit_nm > 0.0 && fabs(torque_nm) >= torque_limit_nm) {
            g_safety *= 0.80;
        }
    }
    if (out_g_safety) *out_g_safety = g_safety;

    double dt = elapsed_t - t_ref;
    if (dt < 0.0) dt = 0.0;
    double r_task = 0.5 * clamp01(succ) + 0.5 * exp(-dt / 6.0);
    double raw = (0.60 * clamp01(q_seg) + 0.25 * r_task + 0.15 * clamp01(c_cf)) * g_safety;
    return clamp01(raw);
}
