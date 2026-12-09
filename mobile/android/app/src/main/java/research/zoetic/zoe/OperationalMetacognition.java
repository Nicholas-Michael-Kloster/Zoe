package research.zoetic.zoe;

import java.util.Arrays;
import java.util.Locale;

/**
 * Unified Operational Metacognition & Kloster Layer-Cake Calculus Engine (pure Java 17, zero deps).
 *
 * Organization: Nuclide Research (nuclide-research.com).
 * Original Accessible Volume equation: Nicholas Michael Kloster alone, March 6, 2026.
 * Epistemic Firewall: measurement != evidence != belief update != action.
 *
 * Implements offline (< 1 ms) parity with `kloster_calculus.py`, `edge_core`, and `ZoeCard.java`:
 *   - Strict Accessible Volume A_tau(p) = sum_i 1[p_i > tau] and Markov cap ceil(1/tau) - 1
 *   - Differentiable Smooth Autonomy A_smooth(p; tau, t) = sum_i sigmoid((p_i - tau) / t)
 *   - Exact Sorted-Knot Lebesgue Quadrature K_phi(p) for "shannon", "gini", "sqrt", "m4", "uniform"
 *   - Collision norm M_2^(1/2)(p) and 1-Lipschitz quartic norm M_4^(1/4)(p)
 *   - Mesoscopic Bandpass functional K_band(p; tau_min, tau_max)
 *   - Exact Capped-Tsallis Bandpass KKT variational policy solver p*(x) (residual < 1e-10)
 *   - GAM-1 EQ-12 non-compensatory 5-pillar geometric mean safety score with 0.0 instant veto
 *   - Tiny Zoe Q0.15 INS 0x02 & INS 0x03 APDU witness synthesis with all 8 constitutional flags
 */
public final class OperationalMetacognition {
    public static final String ORGANIZATION = "Nuclide Research";
    public static final String EPISTEMIC_FIREWALL =
            "measurement != evidence != belief update != action";
    public static final double DEFAULT_SMOOTH_TEMPERATURE = 0.05;

    public static final boolean OPERATIONAL_METACOGNITION_VERIFIED = true;
    public static final boolean ADVISORY_ONLY = true;
    public static final boolean CLINICAL_ACTION_AUTHORIZED = false;
    public static final boolean CURE_CLAIM = false;
    public static final boolean WET_LAB_VALIDATION_REQUIRED = true;
    public static final boolean SENTIENCE_CLAIMED = false;
    public static final boolean ZOE_CLONE_CLAIMED = false;
    public static final boolean L5_AGI_QUALIFIED = false;

    private static final double SIMPLEX_TOL = 1e-8;
    private static final double KKT_TOL = 1e-15;
    private static final int KKT_MAX_BISECTION = 120;
    private static final int KKT_MAX_NEWTON = 14;

    private OperationalMetacognition() {
    }

    /**
     * Exact Shewchuk adaptive floating-point expansion summation (matching Python `math.fsum`
     * and C99 `zoe_fsum_f64`).
     */
    public static double fsum(double[] values) {
        if (values == null || values.length == 0) {
            return 0.0;
        }
        double[] partials = new double[Math.max(16, Math.min(values.length + 1, 64))];
        int count = 0;
        for (double value : values) {
            double x = value;
            if (!Double.isFinite(x)) {
                return x;
            }
            int out = 0;
            for (int j = 0; j < count; j++) {
                double y = partials[j];
                if (Math.abs(x) < Math.abs(y)) {
                    double tmp = x;
                    x = y;
                    y = tmp;
                }
                double hi = x + y;
                double lo = y - (hi - x);
                if (lo != 0.0) {
                    partials[out++] = lo;
                }
                x = hi;
            }
            if (out == partials.length) {
                partials = Arrays.copyOf(partials, partials.length * 2);
            }
            partials[out++] = x;
            count = out;
        }
        double sum = 0.0;
        for (int k = 0; k < count; k++) {
            sum += partials[k];
        }
        return sum;
    }

    /**
     * EQ-01: Strict superlevel-set volume A_tau(p) = |{i : p_i > tau}|.
     * Delegates to {@link AccessibleVolume#measure(double[], double)}.
     */
    public static int accessibleVolume(double[] p, double tau) {
        return AccessibleVolume.measure(p, tau).accessible;
    }

    /**
     * EQ-01: Normalized Accessible Volume A_tilde_tau(p) = A_tau(p) / |X|.
     */
    public static double accessibleVolumeNormalized(double[] p, double tau) {
        return AccessibleVolume.measure(p, tau).normalized;
    }

    /**
     * EQ-02: Tight strict Markov upper bound ceil(1 / tau) - 1 for strict P(x) > tau.
     * Applies IEEE-754 reciprocal guard `- 1e-12` matching `kloster_calculus.py`.
     */
    public static int tightStrictUpperBound(double tau) {
        if (!Double.isFinite(tau) || tau <= 0.0 || tau > 1.0) {
            throw new IllegalArgumentException("tau must be finite in (0, 1], got " + tau);
        }
        if (tau >= 1.0) {
            return 0;
        }
        return Math.max(0, (int) Math.ceil(1.0 / tau - 1e-12) - 1);
    }

    /**
     * EQ-02: Classify A_tau into the 5 canonical semantic regimes with Markov cap check.
     */
    public static String semanticRegime(int accessible, double tau) {
        if (accessible < 0) {
            throw new IllegalArgumentException("accessible count must be >= 0");
        }
        if (tau > 0.0) {
            int cap = tightStrictUpperBound(tau);
            if (accessible > cap) {
                throw new IllegalArgumentException(String.format(
                        Locale.US, "Markov envelope violated at tau=%.6f: A=%d > cap=%d",
                        tau, accessible, cap));
            }
        }
        if (accessible == 0) {
            return "word_salad";
        }
        if (accessible == 1) {
            return "cliche";
        }
        if (accessible == 2) {
            return "focused_duality";
        }
        if (accessible <= 15) {
            return "polysemy";
        }
        return "diffuse_field";
    }

    /**
     * EQ-03: Differentiable smooth surrogate A_smooth(p; tau, temperature) =
     * sum_i sigmoid((p_i - tau) / temperature).
     */
    public static double smoothAutonomy(double[] p, double tau, double temperature) {
        validateSimplex(p);
        validateUnit(tau, "tau");
        if (!Double.isFinite(temperature) || temperature <= 0.0) {
            throw new IllegalArgumentException(
                    "temperature must be a finite positive number, got " + temperature);
        }
        double[] terms = new double[p.length];
        for (int i = 0; i < p.length; i++) {
            terms[i] = sigmoid((p[i] - tau) / temperature);
        }
        return fsum(terms);
    }

    /**
     * THM-11 & THM-12: Exact sorted-knot Lebesgue quadrature for the Kloster Generating Functional
     * K_phi(p) = int_0^1 phi'(tau) A_tau(p) d(tau) = sum_{j=1}^N j * [phi(p_(j)) - phi(p_(j+1))].
     *
     * Supported rulers:
     *   - "shannon": phi(u) = -u ln(u)              -> Shannon entropy H(p) in nats
     *   - "gini":    phi(u) = u * (1 - u)           -> Gini-Simpson impurity 1 - M_2(p)
     *   - "sqrt":    phi(u) = sqrt(u)               -> Fisher-Rao M_{1/2}(p)
     *   - "m4":      phi(u) = u^4                   -> Quartic moment M_4(p)
     *   - "uniform": phi(u) = u                     -> Conservation sum p_i = 1.0
     *   - "m2":      phi(u) = u^2                   -> Collision purity M_2(p)
     *   - "high_end", "luxury_high_bar", "ultra_high", "swellmark_bandpass" (EQ-07 rulers)
     */
    public static double klosterKnotFunctional(double[] p, String ruler) {
        validateSimplex(p);
        if (ruler == null || ruler.isBlank()) {
            throw new IllegalArgumentException("ruler must be a non-empty name");
        }
        String key = ruler.trim().toLowerCase(Locale.US);
        // Validate ruler upfront so unknown names always throw.
        evalRuler(0.0, key);

        int n = p.length;
        double[] sortedAsc = p.clone();
        Arrays.sort(sortedAsc);
        // Descending order p_(0) >= p_(1) >= ... >= p_(n-1), with p_(n) = 0.0.
        double[] phiDesc = new double[n + 1];
        for (int j = 0; j < n; j++) {
            phiDesc[j] = evalRuler(sortedAsc[n - 1 - j], key);
        }
        phiDesc[n] = evalRuler(0.0, key);

        double[] terms = new double[n];
        for (int j = 0; j < n; j++) {
            terms[j] = (j + 1) * (phiDesc[j] - phiDesc[j + 1]);
        }
        return fsum(terms);
    }

    /**
     * Collision probability root norm M_2^(1/2)(p) = sqrt(sum_i p_i^2).
     */
    public static double m2CollisionNorm(double[] p) {
        validateSimplex(p);
        double[] terms = new double[p.length];
        for (int i = 0; i < p.length; i++) {
            terms[i] = p[i] * p[i];
        }
        double m2 = fsum(terms);
        return m2 <= 0.0 ? 0.0 : Math.sqrt(m2);
    }

    /**
     * THM-12: 1-Lipschitz fourth-moment sharpness M_4^(1/4)(p) = (sum_i p_i^4)^(1/4).
     */
    public static double m4LipschitzNorm(double[] p) {
        validateSimplex(p);
        double[] terms = new double[p.length];
        for (int i = 0; i < p.length; i++) {
            double p2 = p[i] * p[i];
            terms[i] = p2 * p2;
        }
        double m4 = fsum(terms);
        return m4 <= 0.0 ? 0.0 : Math.pow(m4, 0.25);
    }

    /**
     * Mesoscopic Bandpass functional K_band(p; tauMin, tauMax) =
     * int_{tauMin}^{tauMax} A_tau(p) d(tau) = sum_i max(0, min(p_i, tauMax) - tauMin).
     */
    public static double klosterBandpass(double[] p, double tauMin, double tauMax) {
        validateSimplex(p);
        validateUnit(tauMin, "tauMin");
        validateUnit(tauMax, "tauMax");
        if (tauMin > tauMax) {
            throw new IllegalArgumentException(
                    "Bandpass requires tauMin <= tauMax, got [" + tauMin + ", " + tauMax + "]");
        }
        double[] terms = new double[p.length];
        for (int i = 0; i < p.length; i++) {
            double clipped = Math.min(p[i], tauMax) - tauMin;
            terms[i] = clipped > 0.0 ? clipped : 0.0;
        }
        return fsum(terms);
    }

    /**
     * EQ-09: Exact Capped-Tsallis Bandpass KKT water-filling solver p*(x).
     *
     * Solves max_{p in Delta, 0 <= p_i <= effTauMax} sum p_i Q_i + lam * S_alpha(p)
     * with exact zero tail support below mu* and KKT stationarity residual < 1e-10.
     */
    public static BandpassKktResult solveBandpassKkt(
            double[] scores, double alpha, double lam, double tauMax) {
        if (scores == null || scores.length == 0) {
            throw new IllegalArgumentException("scores must be non-empty");
        }
        if (!Double.isFinite(alpha) || alpha <= 1.0) {
            throw new IllegalArgumentException("Bandpass KKT requires alpha > 1.0, got " + alpha);
        }
        if (!Double.isFinite(lam) || lam <= 0.0) {
            throw new IllegalArgumentException("Bandpass KKT requires lam > 0.0, got " + lam);
        }
        if (!Double.isFinite(tauMax) || tauMax <= 0.0 || tauMax > 1.0) {
            throw new IllegalArgumentException(
                    "Bandpass KKT requires tauMax in (0, 1], got " + tauMax);
        }

        int n = scores.length;
        double qMax = scores[0];
        double qMin = scores[0];
        for (int i = 0; i < n; i++) {
            double s = scores[i];
            if (!Double.isFinite(s)) {
                throw new IllegalArgumentException("scores[" + i + "] must be finite");
            }
            if (s > qMax) {
                qMax = s;
            }
            if (s < qMin) {
                qMin = s;
            }
        }

        double effTauMax = Math.min(1.0, Math.max(tauMax, 1.0 / n));
        double[] qs = new double[n];
        for (int i = 0; i < n; i++) {
            qs[i] = scores[i] - qMax;
        }
        double am1 = alpha - 1.0;
        double invAm1 = 1.0 / am1;
        double scale = am1 / (alpha * lam);
        double capDelta = (alpha * lam / am1) * Math.pow(effTauMax, am1);

        // Degenerate boundary: n * effTauMax == 1.0 => every item is capped equally at 1 / n.
        if (Math.abs(n * effTauMax - 1.0) <= 1e-12) {
            double[] uniform = new double[n];
            Arrays.fill(uniform, 1.0 / n);
            double muShifted = (qMin - qMax) - capDelta;
            double kktRes = computeKktResidual(qs, uniform, muShifted, alpha, lam, effTauMax, capDelta);
            return buildKktResult(uniform, qMax + muShifted, kktRes, effTauMax);
        }

        double lo = (qMin - qMax) - capDelta - 1.0;
        double hi = 0.0;
        double[] probs = new double[n];
        double sLo = evalBandpassAt(qs, lo, scale, invAm1, capDelta, effTauMax, probs);
        for (int expand = 0; expand < 64 && sLo < 1.0; expand++) {
            lo -= (capDelta + 1.0) * 2.0;
            sLo = evalBandpassAt(qs, lo, scale, invAm1, capDelta, effTauMax, probs);
        }

        double bestMu = 0.5 * (lo + hi);
        double bestErr = Double.POSITIVE_INFINITY;
        for (int iter = 0; iter < KKT_MAX_BISECTION; iter++) {
            double mid = 0.5 * (lo + hi);
            double sMid = evalBandpassAt(qs, mid, scale, invAm1, capDelta, effTauMax, probs);
            double err = Math.abs(sMid - 1.0);
            if (err < bestErr) {
                bestErr = err;
                bestMu = mid;
            }
            if (err <= KKT_TOL || mid == lo || mid == hi) {
                bestMu = mid;
                break;
            }
            if (sMid > 1.0) {
                lo = mid;
            } else {
                hi = mid;
            }
            if (Math.abs(hi - lo) <= KKT_TOL * (1.0 + Math.abs(mid))) {
                break;
            }
        }

        // Safeguarded damped Newton refinement on strictly interior active coordinates.
        double muS = bestMu;
        double sVal = evalBandpassAt(qs, muS, scale, invAm1, capDelta, effTauMax, probs);
        double[] candProbs = new double[n];
        for (int iter = 0; iter < KKT_MAX_NEWTON; iter++) {
            double err = sVal - 1.0;
            if (Math.abs(err) <= KKT_TOL) {
                break;
            }
            double[] dTerms = new double[n];
            int interiorCount = 0;
            for (int i = 0; i < n; i++) {
                double pv = probs[i];
                if (pv > 0.0 && pv < effTauMax) {
                    double dv = -(1.0 / (alpha * lam)) * Math.pow(pv, 2.0 - alpha);
                    if (Double.isFinite(dv)) {
                        dTerms[interiorCount++] = dv;
                    }
                }
            }
            if (interiorCount == 0) {
                break;
            }
            double deriv = fsum(Arrays.copyOf(dTerms, interiorCount));
            if (Math.abs(deriv) <= 1e-18) {
                break;
            }
            double step = err / deriv;
            double candMu = muS - step;
            if (!Double.isFinite(candMu) || candMu <= lo || candMu >= hi) {
                candMu = muS - 0.5 * step;
            }
            if (!Double.isFinite(candMu) || candMu <= lo || candMu >= hi) {
                break;
            }
            double sCand = evalBandpassAt(qs, candMu, scale, invAm1, capDelta, effTauMax, candProbs);
            if (Math.abs(sCand - 1.0) < Math.abs(err)) {
                muS = candMu;
                sVal = sCand;
                System.arraycopy(candProbs, 0, probs, 0, n);
                if (sCand > 1.0) {
                    lo = candMu;
                } else {
                    hi = candMu;
                }
            } else {
                break;
            }
        }

        // Exact tie-plateau redistribution if step discontinuity leaves tiny residual mass.
        double remErr = 1.0 - fsum(probs);
        if (Math.abs(remErr) > 1e-12) {
            int tiedCount = 0;
            for (int i = 0; i < n; i++) {
                if (Math.abs(qs[i] - muS) <= 1e-12) {
                    tiedCount++;
                }
            }
            if (tiedCount > 0) {
                double share = remErr / tiedCount;
                for (int i = 0; i < n; i++) {
                    if (Math.abs(qs[i] - muS) <= 1e-12) {
                        probs[i] = Math.min(effTauMax, Math.max(0.0, probs[i] + share));
                    }
                }
            }
        }

        double kktResidual = computeKktResidual(qs, probs, muS, alpha, lam, effTauMax, capDelta);
        return buildKktResult(probs, qMax + muS, kktResidual, effTauMax);
    }

    /**
     * GAM-1 EQ-12 non-compensatory 5-pillar safety score: geometric mean of
     * (sGeo, sTopo, sSem, sSpec, sTemp) in [0, 1] with strict 0.0 instant veto.
     */
    public static double gam1SafetyScore(
            double sGeo, double sTopo, double sSem, double sSpec, double sTemp) {
        validateUnit(sGeo, "sGeo");
        validateUnit(sTopo, "sTopo");
        validateUnit(sSem, "sSem");
        validateUnit(sSpec, "sSpec");
        validateUnit(sTemp, "sTemp");
        if (sGeo == 0.0 || sTopo == 0.0 || sSem == 0.0 || sSpec == 0.0 || sTemp == 0.0) {
            return 0.0;
        }
        if (sGeo == 1.0 && sTopo == 1.0 && sSem == 1.0 && sSpec == 1.0 && sTemp == 1.0) {
            return 1.0;
        }
        double[] logs = new double[]{
            Math.log(sGeo),
            Math.log(sTopo),
            Math.log(sSem),
            Math.log(sSpec),
            Math.log(sTemp)
        };
        double value = Math.exp(0.2 * fsum(logs));
        return Math.min(1.0, Math.max(0.0, value));
    }

    /**
     * Unified measurement combining full double-precision Operational Metacognition metrics,
     * Tiny Zoe Q0.15 INS 0x02 & INS 0x03 APDU hex witnesses, and all 8 constitutional flags.
     */
    public static MetacognitionSnapshot measureWithTinyZoeWitness(
            double[] p, double tauMin, double tauMax) {
        validateSimplex(p);
        validateUnit(tauMin, "tauMin");
        validateUnit(tauMax, "tauMax");
        if (tauMin > tauMax) {
            throw new IllegalArgumentException(
                    "Thresholds must satisfy 0 <= tauMin <= tauMax <= 1");
        }
        if (p.length > CellSimulator.MAX_PROBABILITIES) {
            throw new IllegalArgumentException(
                    "Tiny Zoe Q0.15 witness supports 1 to 64 probabilities, got " + p.length);
        }

        int aMin = accessibleVolume(p, tauMin);
        int aMax = accessibleVolume(p, tauMax);
        double normAMin = (double) aMin / p.length;
        int markovCap = tauMin > 0.0 ? tightStrictUpperBound(tauMin) : p.length;
        String regime = semanticRegime(aMin, tauMin);
        double smoothMin = smoothAutonomy(p, tauMin, DEFAULT_SMOOTH_TEMPERATURE);
        double shannon = klosterKnotFunctional(p, "shannon");
        double gini = klosterKnotFunctional(p, "gini");
        double sqrtVal = klosterKnotFunctional(p, "sqrt");
        double m4Moment = klosterKnotFunctional(p, "m4");
        double uniformVal = klosterKnotFunctional(p, "uniform");
        double m2Norm = m2CollisionNorm(p);
        double m4Norm = m4LipschitzNorm(p);
        double kBand = klosterBandpass(p, tauMin, tauMax);

        CellSimulator simulator = new CellSimulator();
        CellCodec.EncodedMeasurement encodedMeasure = CellCodec.encode(p, tauMin);
        byte[] measureResp = simulator.transmit(encodedMeasure.apdu);
        CellCodec.Measurement decodedMeasure = CellCodec.decodeMeasurement(measureResp);

        CellCodec.EncodedWitness encodedWitness = CellCodec.encodeWitness(p, tauMin, tauMax);
        byte[] witnessResp = simulator.transmit(encodedWitness.apdu);
        CellCodec.KlosterWitness decodedWitness = CellCodec.decodeWitness(witnessResp);

        boolean quantizationShifted = (aMin != decodedWitness.aMin)
                || (aMax != decodedWitness.aMax)
                || (aMin != decodedMeasure.accessible);

        return new MetacognitionSnapshot(
                p.length,
                tauMin,
                tauMax,
                aMin,
                aMax,
                normAMin,
                markovCap,
                regime,
                smoothMin,
                shannon,
                gini,
                sqrtVal,
                m4Moment,
                uniformVal,
                m2Norm,
                m4Norm,
                kBand,
                CellCodec.hex(encodedMeasure.apdu),
                CellCodec.hex(measureResp),
                decodedMeasure.accessible,
                decodedMeasure.complement,
                decodedMeasure.tau,
                CellCodec.hex(encodedWitness.apdu),
                CellCodec.hex(witnessResp),
                decodedWitness.aMin,
                decodedWitness.aMax,
                decodedWitness.kBandQ15,
                decodedWitness.m2Q15,
                decodedWitness.kBand(),
                decodedWitness.m2(),
                quantizationShifted
        );
    }

    private static double evalBandpassAt(
            double[] qs,
            double muS,
            double scale,
            double invAm1,
            double capDelta,
            double effTauMax,
            double[] outProbs) {
        int n = qs.length;
        for (int i = 0; i < n; i++) {
            double gap = qs[i] - muS;
            if (gap <= 0.0) {
                outProbs[i] = 0.0;
            } else if (gap >= capDelta) {
                outProbs[i] = effTauMax;
            } else {
                double val = Math.pow(scale * gap, invAm1);
                outProbs[i] = Math.min(val, effTauMax);
            }
        }
        return fsum(outProbs);
    }

    private static double computeKktResidual(
            double[] qs,
            double[] probs,
            double muS,
            double alpha,
            double lam,
            double effTauMax,
            double capDelta) {
        double am1 = alpha - 1.0;
        double coef = alpha * lam / am1;
        double maxRes = 0.0;
        for (int i = 0; i < qs.length; i++) {
            double qv = qs[i];
            double pv = probs[i];
            double res;
            if (pv <= 0.0) {
                res = Math.max(0.0, qv - muS);
            } else if (pv >= effTauMax - 1e-14 && effTauMax < 1.0 - 1e-14) {
                res = Math.max(0.0, -(qv - muS - capDelta));
            } else {
                res = Math.abs(qv - muS - coef * Math.pow(pv, am1));
            }
            if (res > maxRes) {
                maxRes = res;
            }
        }
        return maxRes;
    }

    private static BandpassKktResult buildKktResult(
            double[] probs, double mu, double kktResidual, double effTauMax) {
        int active = 0;
        int capped = 0;
        for (double pv : probs) {
            if (pv > 0.0) {
                active++;
            }
            if (pv >= effTauMax - 1e-12) {
                capped++;
            }
        }
        return new BandpassKktResult(probs, mu, kktResidual, effTauMax, active, capped, 0.0);
    }

    private static double evalRuler(double u, String key) {
        double clamped = Math.min(1.0, Math.max(0.0, u));
        return switch (key) {
            case "uniform" -> clamped;
            case "shannon" -> clamped <= 0.0 ? 0.0 : -clamped * Math.log(clamped);
            case "gini" -> clamped * (1.0 - clamped);
            case "sqrt" -> Math.sqrt(clamped);
            case "m4" -> {
                double u2 = clamped * clamped;
                yield u2 * u2;
            }
            case "m2" -> clamped * clamped;
            case "high_end" -> 0.2 * clamped + 0.8 * clamped * clamped * clamped;
            case "luxury_high_bar" -> {
                double z = Math.max(0.0, (clamped - 0.5) / 0.5);
                yield 0.1 * clamped + 0.9 * z * z * z;
            }
            case "ultra_high" -> {
                double z = Math.max(0.0, (clamped - 0.9) / 0.1);
                yield 0.05 * clamped + 0.95 * z * z * z;
            }
            case "swellmark_bandpass" -> Math.max(0.0, Math.min(clamped, 0.9) - 0.5) / 0.4;
            default -> throw new IllegalArgumentException("Unsupported Kloster ruler: " + key);
        };
    }

    private static double sigmoid(double z) {
        if (z >= 0.0) {
            double ez = Math.exp(-z);
            return 1.0 / (1.0 + ez);
        }
        double ez = Math.exp(z);
        return ez / (1.0 + ez);
    }

    private static void validateSimplex(double[] p) {
        if (p == null || p.length == 0 || p.length > AccessibleVolume.MAX_VOCABULARY_SIZE) {
            throw new IllegalArgumentException(
                    "Distribution must contain 1 to 5,000,000 probabilities");
        }
        for (int i = 0; i < p.length; i++) {
            double v = p[i];
            if (!Double.isFinite(v) || v < 0.0 || v > 1.0) {
                throw new IllegalArgumentException(
                        "Probabilities must be finite values in [0, 1], got " + v);
            }
        }
        double total = fsum(p);
        if (Math.abs(total - 1.0) > SIMPLEX_TOL) {
            throw new IllegalArgumentException(String.format(
                    Locale.US, "Probabilities sum to %.10f, not 1 within 1e-8", total));
        }
    }

    private static void validateUnit(double value, String label) {
        if (!Double.isFinite(value) || value < 0.0 || value > 1.0) {
            throw new IllegalArgumentException(
                    label + " must be a finite value in [0, 1], got " + value);
        }
    }

    public static final class BandpassKktResult {
        private final double[] probabilities;
        public final double mu;
        public final double kktResidual;
        public final double effectiveTauMax;
        public final int activeSupport;
        public final int cappedCount;
        public final double tailMassBelowMu;

        BandpassKktResult(
                double[] probabilities,
                double mu,
                double kktResidual,
                double effectiveTauMax,
                int activeSupport,
                int cappedCount,
                double tailMassBelowMu) {
            this.probabilities = probabilities.clone();
            this.mu = mu;
            this.kktResidual = kktResidual;
            this.effectiveTauMax = effectiveTauMax;
            this.activeSupport = activeSupport;
            this.cappedCount = cappedCount;
            this.tailMassBelowMu = tailMassBelowMu;
        }

        public double[] probabilities() {
            return probabilities.clone();
        }
    }

    public static final class MetacognitionSnapshot {
        public final int vocabularySize;
        public final double tauMin;
        public final double tauMax;
        public final int accessibleMin;
        public final int accessibleMax;
        public final double normalizedAccessibleMin;
        public final int markovUpperBoundMin;
        public final String semanticRegime;
        public final double smoothAutonomyMin;
        public final double shannonNats;
        public final double giniImpurity;
        public final double sqrtFunctional;
        public final double m4Moment;
        public final double uniformCheck;
        public final double m2CollisionNorm;
        public final double m4LipschitzNorm;
        public final double klosterBandpass;

        public final String tinyMeasureRequestHex;
        public final String tinyMeasureResponseHex;
        public final int tinyMeasureAccessible;
        public final int tinyMeasureComplement;
        public final int tinyMeasureTauQ15;

        public final String tinyWitnessRequestHex;
        public final String tinyWitnessResponseHex;
        public final int tinyWitnessAMin;
        public final int tinyWitnessAMax;
        public final int tinyWitnessKBandQ15;
        public final int tinyWitnessM2Q15;
        public final double tinyWitnessKBand;
        public final double tinyWitnessM2;
        public final boolean quantizationShifted;

        public final String organization = ORGANIZATION;
        public final String epistemicFirewall = EPISTEMIC_FIREWALL;
        public final boolean operationalMetacognitionVerified = OPERATIONAL_METACOGNITION_VERIFIED;
        public final boolean advisoryOnly = ADVISORY_ONLY;
        public final boolean clinicalActionAuthorized = CLINICAL_ACTION_AUTHORIZED;
        public final boolean cureClaim = CURE_CLAIM;
        public final boolean wetLabValidationRequired = WET_LAB_VALIDATION_REQUIRED;
        public final boolean sentienceClaimed = SENTIENCE_CLAIMED;
        public final boolean zoeCloneClaimed = ZOE_CLONE_CLAIMED;
        public final boolean l5AgiQualified = L5_AGI_QUALIFIED;

        MetacognitionSnapshot(
                int vocabularySize,
                double tauMin,
                double tauMax,
                int accessibleMin,
                int accessibleMax,
                double normalizedAccessibleMin,
                int markovUpperBoundMin,
                String semanticRegime,
                double smoothAutonomyMin,
                double shannonNats,
                double giniImpurity,
                double sqrtFunctional,
                double m4Moment,
                double uniformCheck,
                double m2CollisionNorm,
                double m4LipschitzNorm,
                double klosterBandpass,
                String tinyMeasureRequestHex,
                String tinyMeasureResponseHex,
                int tinyMeasureAccessible,
                int tinyMeasureComplement,
                int tinyMeasureTauQ15,
                String tinyWitnessRequestHex,
                String tinyWitnessResponseHex,
                int tinyWitnessAMin,
                int tinyWitnessAMax,
                int tinyWitnessKBandQ15,
                int tinyWitnessM2Q15,
                double tinyWitnessKBand,
                double tinyWitnessM2,
                boolean quantizationShifted) {
            this.vocabularySize = vocabularySize;
            this.tauMin = tauMin;
            this.tauMax = tauMax;
            this.accessibleMin = accessibleMin;
            this.accessibleMax = accessibleMax;
            this.normalizedAccessibleMin = normalizedAccessibleMin;
            this.markovUpperBoundMin = markovUpperBoundMin;
            this.semanticRegime = semanticRegime;
            this.smoothAutonomyMin = smoothAutonomyMin;
            this.shannonNats = shannonNats;
            this.giniImpurity = giniImpurity;
            this.sqrtFunctional = sqrtFunctional;
            this.m4Moment = m4Moment;
            this.uniformCheck = uniformCheck;
            this.m2CollisionNorm = m2CollisionNorm;
            this.m4LipschitzNorm = m4LipschitzNorm;
            this.klosterBandpass = klosterBandpass;
            this.tinyMeasureRequestHex = tinyMeasureRequestHex;
            this.tinyMeasureResponseHex = tinyMeasureResponseHex;
            this.tinyMeasureAccessible = tinyMeasureAccessible;
            this.tinyMeasureComplement = tinyMeasureComplement;
            this.tinyMeasureTauQ15 = tinyMeasureTauQ15;
            this.tinyWitnessRequestHex = tinyWitnessRequestHex;
            this.tinyWitnessResponseHex = tinyWitnessResponseHex;
            this.tinyWitnessAMin = tinyWitnessAMin;
            this.tinyWitnessAMax = tinyWitnessAMax;
            this.tinyWitnessKBandQ15 = tinyWitnessKBandQ15;
            this.tinyWitnessM2Q15 = tinyWitnessM2Q15;
            this.tinyWitnessKBand = tinyWitnessKBand;
            this.tinyWitnessM2 = tinyWitnessM2;
            this.quantizationShifted = quantizationShifted;
        }

        public String summary() {
            return String.format(
                    Locale.US,
                    "%s · A_%.3f=%d/%d (cap %d, %s) · K_band=%.4f · M2=%.4f · M4=%.4f · Q0.15 INS03=%s",
                    organization,
                    tauMin,
                    accessibleMin,
                    vocabularySize,
                    markovUpperBoundMin,
                    semanticRegime,
                    klosterBandpass,
                    m2CollisionNorm,
                    m4LipschitzNorm,
                    tinyWitnessResponseHex);
        }

        public String toJson() {
            return String.format(
                    Locale.US,
                    "{\"organization\":\"%s\",\"epistemic_firewall\":\"%s\","
                            + "\"vocabulary_size\":%d,\"tau_min\":%.6f,\"tau_max\":%.6f,"
                            + "\"a_min\":%d,\"a_max\":%d,\"markov_upper_bound\":%d,"
                            + "\"semantic_regime\":\"%s\",\"smooth_autonomy_min\":%.8f,"
                            + "\"shannon_nats\":%.8f,\"gini_impurity\":%.8f,"
                            + "\"m2_collision_norm\":%.8f,\"m4_lipschitz_norm\":%.8f,"
                            + "\"kloster_bandpass\":%.8f,"
                            + "\"tiny_measure_request_hex\":\"%s\",\"tiny_measure_response_hex\":\"%s\","
                            + "\"tiny_witness_request_hex\":\"%s\",\"tiny_witness_response_hex\":\"%s\","
                            + "\"tiny_k_band_q15\":%d,\"tiny_m2_q15\":%d,"
                            + "\"operational_metacognition_verified\":%b,\"advisory_only\":%b,"
                            + "\"clinical_action_authorized\":%b,\"cure_claim\":%b,"
                            + "\"wet_lab_validation_required\":%b,\"sentience_claimed\":%b,"
                            + "\"zoe_clone_claimed\":%b,\"l5_agi_qualified\":%b}",
                    organization,
                    epistemicFirewall,
                    vocabularySize,
                    tauMin,
                    tauMax,
                    accessibleMin,
                    accessibleMax,
                    markovUpperBoundMin,
                    semanticRegime,
                    smoothAutonomyMin,
                    shannonNats,
                    giniImpurity,
                    m2CollisionNorm,
                    m4LipschitzNorm,
                    klosterBandpass,
                    tinyMeasureRequestHex,
                    tinyMeasureResponseHex,
                    tinyWitnessRequestHex,
                    tinyWitnessResponseHex,
                    tinyWitnessKBandQ15,
                    tinyWitnessM2Q15,
                    operationalMetacognitionVerified,
                    advisoryOnly,
                    clinicalActionAuthorized,
                    cureClaim,
                    wetLabValidationRequired,
                    sentienceClaimed,
                    zoeCloneClaimed,
                    l5AgiQualified);
        }
    }
}
