package research.nuclide.zoe.card;

import javacard.framework.APDU;
import javacard.framework.Applet;
import javacard.framework.ISO7816;
import javacard.framework.ISOException;
import javacard.framework.Util;

public final class ZoeCard extends Applet {
    private static final byte CLA = (byte) 0x80;
    private static final byte INS_INFO = 0x01;
    private static final byte INS_MEASURE = 0x02;
    private static final byte INS_KLOSTER_WITNESS = 0x03;
    private static final byte MAX_PROBABILITIES = 64;
    private static final short MAX_DATA_LENGTH = 130;
    private static final short MAX_WITNESS_DATA_LENGTH = 132;
    private static final short Q15_ONE = (short) 0x8000;
    private static final byte[] INFO = {
        1, MAX_PROBABILITIES,
        0x5a, 0x4f, 0x45, 0x2f, 0x4e, 0x55,
        0x43, 0x4c, 0x49, 0x44, 0x45,
        1
    };

    private ZoeCard() {
        register();
    }

    public static void install(byte[] buffer, short offset, byte length) {
        new ZoeCard();
    }

    public void process(APDU apdu) {
        if (selectingApplet()) {
            return;
        }
        byte[] buffer = apdu.getBuffer();
        if (buffer[ISO7816.OFFSET_CLA] != CLA) {
            ISOException.throwIt(ISO7816.SW_CLA_NOT_SUPPORTED);
        }
        if (buffer[ISO7816.OFFSET_P1] != 0 || buffer[ISO7816.OFFSET_P2] != 0) {
            ISOException.throwIt(ISO7816.SW_INCORRECT_P1P2);
        }
        byte instruction = buffer[ISO7816.OFFSET_INS];
        if (instruction == INS_INFO) {
            info(apdu, buffer);
        } else if (instruction == INS_MEASURE) {
            measure(apdu, buffer);
        } else if (instruction == INS_KLOSTER_WITNESS) {
            klosterWitness(apdu, buffer);
        } else {
            ISOException.throwIt(ISO7816.SW_INS_NOT_SUPPORTED);
        }
    }

    private void info(APDU apdu, byte[] buffer) {
        if (apdu.setIncomingAndReceive() != 0) {
            ISOException.throwIt(ISO7816.SW_WRONG_LENGTH);
        }
        short length = (short) INFO.length;
        Util.arrayCopyNonAtomic(INFO, (short) 0, buffer, (short) 0, length);
        apdu.setOutgoingAndSend((short) 0, length);
    }

    private void measure(APDU apdu, byte[] buffer) {
        short length = apdu.setIncomingAndReceive();
        if (length < 4 || length > MAX_DATA_LENGTH || (length & 1) != 0) {
            ISOException.throwIt(ISO7816.SW_WRONG_LENGTH);
        }
        short offset = ISO7816.OFFSET_CDATA;
        short tau = readQ15(buffer, offset);
        if (tau < 0 && tau != Q15_ONE) {
            ISOException.throwIt(ISO7816.SW_DATA_INVALID);
        }
        short accessible = 0;
        short count = 0;
        short sumHigh = 0;
        short sumLow = 0;
        short end = (short) (offset + length);
        for (offset += 2; offset < end; offset += 2) {
            short probability = readQ15(buffer, offset);
            if (probability < 0 && probability != Q15_ONE) {
                ISOException.throwIt(ISO7816.SW_DATA_INVALID);
            }
            short previous = sumLow;
            sumLow += probability;
            if ((sumLow & 0xffff) < (previous & 0xffff)) {
                sumHigh++;
            }
            if ((probability & 0xffff) > (tau & 0xffff)) {
                accessible++;
            }
            count++;
        }
        if (sumHigh != 0 || sumLow != Q15_ONE) {
            ISOException.throwIt(ISO7816.SW_DATA_INVALID);
        }
        writeShort(buffer, (short) 0, accessible);
        writeShort(buffer, (short) 2, (short) (count - accessible));
        writeShort(buffer, (short) 4, count);
        writeShort(buffer, (short) 6, tau);
        apdu.setOutgoingAndSend((short) 0, (short) 8);
    }

    private void klosterWitness(APDU apdu, byte[] buffer) {
        short length = apdu.setIncomingAndReceive();
        if (length < 6 || length > MAX_WITNESS_DATA_LENGTH || (length & 1) != 0) {
            ISOException.throwIt(ISO7816.SW_WRONG_LENGTH);
        }
        short offset = ISO7816.OFFSET_CDATA;
        short tauMin = readQ15(buffer, offset);
        if (tauMin < 0 && tauMin != Q15_ONE) {
            ISOException.throwIt(ISO7816.SW_DATA_INVALID);
        }
        short tauMax = readQ15(buffer, (short) (offset + 2));
        if (tauMax < 0 && tauMax != Q15_ONE) {
            ISOException.throwIt(ISO7816.SW_DATA_INVALID);
        }
        if (greaterQ15(tauMin, tauMax)) {
            ISOException.throwIt(ISO7816.SW_DATA_INVALID);
        }
        short aMin = 0;
        short aMax = 0;
        short kBandQ15 = 0;
        short m2Q15 = 0;
        short remaining = Q15_ONE;
        short end = (short) (offset + length);
        for (offset += 4; offset < end; offset += 2) {
            short probability = readQ15(buffer, offset);
            if (probability < 0 && probability != Q15_ONE) {
                ISOException.throwIt(ISO7816.SW_DATA_INVALID);
            }
            if (greaterQ15(probability, remaining)) {
                ISOException.throwIt(ISO7816.SW_DATA_INVALID);
            }
            remaining = (short) (remaining - probability);
            if (greaterQ15(probability, tauMin)) {
                aMin++;
                short capped = greaterQ15(probability, tauMax) ? tauMax : probability;
                kBandQ15 = (short) (kBandQ15 + (short) (capped - tauMin));
            }
            if (greaterQ15(probability, tauMax)) {
                aMax++;
            }
            m2Q15 = (short) (m2Q15 + squareQ15(probability));
        }
        if (remaining != 0) {
            ISOException.throwIt(ISO7816.SW_DATA_INVALID);
        }
        writeShort(buffer, (short) 0, aMin);
        writeShort(buffer, (short) 2, aMax);
        writeShort(buffer, (short) 4, kBandQ15);
        writeShort(buffer, (short) 6, m2Q15);
        apdu.setOutgoingAndSend((short) 0, (short) 8);
    }

    private static boolean greaterQ15(short left, short right) {
        if (left == right) {
            return false;
        }
        if (left == Q15_ONE) {
            return true;
        }
        if (right == Q15_ONE) {
            return false;
        }
        return left > right;
    }

    static short squareQ15(short value) {
        if (value == Q15_ONE) {
            return Q15_ONE;
        }
        short a = (short) (value >>> 10);
        short b = (short) ((value >>> 5) & 0x1f);
        short c = (short) (value & 0x1f);
        short t0 = (short) (((short) (c * c)) >>> 5);
        short t1 = (short) ((short) ((short) (2 * b) * c) + t0);
        short t2 = (short) ((short) (b * b) + (short) ((short) (2 * a) * c) + (short) (t1 >>> 5));
        return (short) ((short) (((short) (a * a)) << 5) + (short) ((short) (2 * a) * b) + (short) (t2 >>> 5));
    }

    private static short readQ15(byte[] buffer, short offset) {
        return (short) (((buffer[offset] & 0xff) << 8) | (buffer[(short) (offset + 1)] & 0xff));
    }

    private static void writeShort(byte[] buffer, short offset, short value) {
        buffer[offset] = (byte) (value >>> 8);
        buffer[(short) (offset + 1)] = (byte) value;
    }
}
