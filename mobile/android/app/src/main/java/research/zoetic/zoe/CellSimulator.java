package research.zoetic.zoe;

import java.util.Arrays;

/**
 * Native Android behavioral model of the Tiny Zoe Java Card applet (`ZoeCard.java`).
 *
 * Organization: Nuclide Research (nuclide-research.com).
 * Matches `ZoeCard.java` bit-for-bit across:
 *   - INS 0x01 (INS_INFO): returns 14-byte identity + 0x9000.
 *   - INS 0x02 (INS_MEASURE): strict superlevel count A_tau(p) in unsigned Q0.15.
 *   - INS 0x03 (INS_KLOSTER_WITNESS): exact Q0.15 bandpass witness (a_min, a_max, k_band_q15, m2_q15)
 *     using short-safe Q0.15 squaring identical to Java Card 16-bit arithmetic.
 *
 * Pure in-memory behavioral model: no SIM, NFC, storage, network, or external action.
 */
final class CellSimulator {
    static final int MAX_PROBABILITIES = 64;
    static final int MAX_MEASURE_REQUEST_BYTES = 135;
    static final int MAX_WITNESS_REQUEST_BYTES = 137;
    static final int MAX_REQUEST_BYTES = MAX_WITNESS_REQUEST_BYTES;
    static final int BUDGET_BYTES = 1_900_000;
    private static final int SCALE = 1 << 15;
    private static final int MAX_MEASURE_DATA_LENGTH = 130;
    private static final int MAX_WITNESS_DATA_LENGTH = 132;
    private static final int SUCCESS = 0x9000;
    private static final int WRONG_LENGTH = 0x6700;
    private static final int DATA_INVALID = 0x6984;
    private static final int INCORRECT_P1P2 = 0x6a86;
    private static final int INS_NOT_SUPPORTED = 0x6d00;
    private static final int CLA_NOT_SUPPORTED = 0x6e00;
    private static final byte[] INFO = {
        1, MAX_PROBABILITIES,
        0x5a, 0x4f, 0x45, 0x2f, 0x4e, 0x55,
        0x43, 0x4c, 0x49, 0x44, 0x45,
        1
    };

    byte[] transmit(byte[] command) {
        if (command == null) {
            throw new IllegalArgumentException("APDU command is required");
        }
        if (command.length < 4) {
            return status(WRONG_LENGTH);
        }
        if (command[0] != CellCodec.CLA) {
            return status(CLA_NOT_SUPPORTED);
        }
        if (command[2] != 0 || command[3] != 0) {
            return status(INCORRECT_P1P2);
        }
        byte instruction = command[1];
        if (instruction == CellCodec.INS_INFO) {
            return command.length == 4 ? response(INFO, SUCCESS) : status(WRONG_LENGTH);
        }
        if (instruction == CellCodec.INS_MEASURE) {
            return measure(command);
        }
        if (instruction == CellCodec.INS_KLOSTER_WITNESS) {
            return klosterWitness(command);
        }
        return status(INS_NOT_SUPPORTED);
    }

    private static byte[] measure(byte[] command) {
        if (command.length < 5 || command.length > MAX_MEASURE_REQUEST_BYTES) {
            return status(WRONG_LENGTH);
        }
        int length = command[4] & 0xff;
        if (length < 4 || length > MAX_MEASURE_DATA_LENGTH
                || (length & 1) != 0 || command.length != length + 5) {
            return status(WRONG_LENGTH);
        }
        int tau = unsignedShort(command, 5);
        if (tau > SCALE) {
            return status(DATA_INVALID);
        }
        int accessible = 0;
        int count = 0;
        long total = 0;
        for (int offset = 7; offset < command.length; offset += 2) {
            int probability = unsignedShort(command, offset);
            if (probability > SCALE) {
                return status(DATA_INVALID);
            }
            total += probability;
            if (probability > tau) {
                accessible++;
            }
            count++;
        }
        if (total != SCALE) {
            return status(DATA_INVALID);
        }
        byte[] data = new byte[8];
        writeShort(data, 0, accessible);
        writeShort(data, 2, count - accessible);
        writeShort(data, 4, count);
        writeShort(data, 6, tau);
        return response(data, SUCCESS);
    }

    private static byte[] klosterWitness(byte[] command) {
        if (command.length < 5 || command.length > MAX_WITNESS_REQUEST_BYTES) {
            return status(WRONG_LENGTH);
        }
        int length = command[4] & 0xff;
        if (length < 6 || length > MAX_WITNESS_DATA_LENGTH
                || (length & 1) != 0 || command.length != length + 5) {
            return status(WRONG_LENGTH);
        }
        int tauMin = unsignedShort(command, 5);
        int tauMax = unsignedShort(command, 7);
        if (tauMin > SCALE || tauMax > SCALE || tauMin > tauMax) {
            return status(DATA_INVALID);
        }
        int aMin = 0;
        int aMax = 0;
        int kBandQ15 = 0;
        int m2Q15 = 0;
        long total = 0;
        for (int offset = 9; offset < command.length; offset += 2) {
            int probability = unsignedShort(command, offset);
            if (probability > SCALE) {
                return status(DATA_INVALID);
            }
            total += probability;
            if (probability > tauMin) {
                aMin++;
            }
            if (probability > tauMax) {
                aMax++;
            }
            int capped = Math.min(probability, tauMax);
            if (capped > tauMin) {
                kBandQ15 += (capped - tauMin);
            }
            m2Q15 += q15Square(probability);
        }
        if (total != SCALE) {
            return status(DATA_INVALID);
        }
        byte[] data = new byte[8];
        writeShort(data, 0, aMin);
        writeShort(data, 2, aMax);
        writeShort(data, 4, kBandQ15);
        writeShort(data, 6, m2Q15);
        return response(data, SUCCESS);
    }

    /**
     * Exact Java Card 16-bit short-safe Q0.15 squaring: returns floor((p * p) / 32768)
     * for unsigned Q0.15 values p in [0, 0x8000], identical to ((p * p) >>> 15).
     */
    static int q15Square(int p) {
        if (p == SCALE) {
            return SCALE;
        }
        short hi = (short) (p >>> 8);       // 0..127
        short lo = (short) (p & 0xff);      // 0..255
        short hiSq = (short) (hi * hi);     // 0..16129
        short cross = (short) (hi * lo);    // 0..32385
        short loHi = (short) (lo >>> 4);    // 0..15
        short loLo = (short) (lo & 0x0f);   // 0..15
        // lo^2 = (loHi*16 + loLo)^2 = loHi^2*256 + 32*loHi*loLo + loLo^2 (max 65025).
        // Combine remainder of 512*(cross & 0x3f) + lo^2 divided by 32768 without overflow.
        int crossRem = cross & 0x3f;
        int loSq = (loHi * loHi) * 256 + 32 * (loHi * loLo) + (loLo * loLo);
        int carry = ((crossRem << 9) + loSq) >>> 15;
        return (hiSq << 1) + (cross >>> 6) + carry;
    }

    private static byte[] status(int status) {
        return new byte[]{(byte) (status >>> 8), (byte) status};
    }

    private static byte[] response(byte[] data, int status) {
        byte[] response = Arrays.copyOf(data, data.length + 2);
        response[response.length - 2] = (byte) (status >>> 8);
        response[response.length - 1] = (byte) status;
        return response;
    }

    private static int unsignedShort(byte[] data, int offset) {
        return ((data[offset] & 0xff) << 8) | (data[offset + 1] & 0xff);
    }

    private static void writeShort(byte[] data, int offset, int value) {
        data[offset] = (byte) (value >>> 8);
        data[offset + 1] = (byte) value;
    }
}
