package research.nuclide.zoe.card;

import static org.junit.Assert.assertArrayEquals;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

import com.licel.jcardsim.smartcardio.CardSimulator;
import com.licel.jcardsim.utils.AIDUtil;

import javacard.framework.AID;

import javax.smartcardio.CommandAPDU;
import javax.smartcardio.ResponseAPDU;

import org.junit.Before;
import org.junit.Test;

public final class ZoeCardTest {
    private static final String APPLET_AID = "F24E75636C6964655A6F6501";
    private CardSimulator simulator;

    @Before
    public void setUp() {
        simulator = new CardSimulator();
        AID aid = AIDUtil.create(APPLET_AID);
        simulator.installApplet(aid, ZoeCard.class);
        assertTrue(simulator.selectApplet(aid));
    }

    @Test
    public void identifiesBoundedProtocol() {
        ResponseAPDU response = command(0x01);
        assertEquals(0x9000, response.getSW());
        byte[] data = response.getData();
        assertEquals(14, data.length);
        assertEquals(1, data[0]);
        assertEquals(64, data[1]);
        assertEquals(1, data[13]);
        assertEquals("ZOE/NUCLIDE", new String(data, 2, 11));
    }

    @Test
    public void workedExampleUsesStrictThreshold() {
        assertMeasurement(1638, new int[]{22938, 6554, 2621, 655}, 3);
        assertMeasurement(6554, new int[]{22938, 6554, 2621, 655}, 1);
    }

    @Test
    public void sharedBoundaryFixturesPass() {
        assertMeasurement(0, new int[]{8192, 8192, 8192, 8192}, 4);
        assertMeasurement(32768, new int[]{8192, 8192, 8192, 8192}, 0);
        assertMeasurement(0, new int[]{32768, 0, 0}, 1);
    }

    @Test
    public void acceptsExactlySixtyFourProbabilities() {
        int[] probabilities = new int[64];
        for (int index = 0; index < probabilities.length; index++) {
            probabilities[index] = 512;
        }
        assertMeasurement(511, probabilities, 64);
    }

    @Test
    public void repeatedMeasurementIsDeterministic() {
        byte[] request = measurement(1638, new int[]{22938, 6554, 2621, 655});
        ResponseAPDU first = transmit(new CommandAPDU(0x80, 0x02, 0, 0, request));
        ResponseAPDU second = transmit(new CommandAPDU(0x80, 0x02, 0, 0, request));
        assertEquals(0x9000, first.getSW());
        assertArrayEquals(first.getBytes(), second.getBytes());
    }

    @Test
    public void rejectsInvalidLengths() {
        assertEquals(0x6700, transmit(new CommandAPDU(0x80, 0x02, 0, 0, new byte[0])).getSW());
        assertEquals(0x6700, transmit(new CommandAPDU(0x80, 0x02, 0, 0, new byte[2])).getSW());
        assertEquals(0x6700, transmit(new CommandAPDU(0x80, 0x02, 0, 0, new byte[5])).getSW());
        assertEquals(0x6700, transmit(new CommandAPDU(0x80, 0x02, 0, 0, new byte[132])).getSW());
        assertEquals(0x6700, transmit(new CommandAPDU(0x80, 0x01, 0, 0, new byte[]{1})).getSW());
    }

    @Test
    public void rejectsInvalidDistributionsAndThresholds() {
        assertEquals(0x6984, measurementStatus(0, new int[]{1, 1}));
        assertEquals(0x6984, measurementStatus(0, new int[]{32769, -1}));
        assertEquals(0x6984, measurementStatus(32769, new int[]{32768, 0}));
    }

    @Test
    public void rejectsUnsupportedHeaders() {
        assertEquals(0x6e00, transmit(new CommandAPDU(0x00, 0x01, 0, 0)).getSW());
        assertEquals(0x6d00, command(0x7f).getSW());
        assertEquals(0x6a86, transmit(new CommandAPDU(0x80, 0x01, 1, 0)).getSW());
    }

    @Test
    public void klosterWitnessWorkedExampleAndBandpass() {
        // [0.70, 0.20, 0.08, 0.02] -> [22938, 6554, 2621, 655], tau_min=0.05 (1638), tau_max=0.25 (8192)
        // a_min=3, a_max=1, k_band_q15=12453, m2_q15=17588
        assertWitness(1638, 8192, new int[]{22938, 6554, 2621, 655}, 3, 1, 12453, 17588);
    }

    @Test
    public void klosterWitnessUniformAndPointMassCollisionEnergy() {
        // Uniform 4-way [8192, 8192, 8192, 8192]: m2 = 4 * ((8192^2) >> 15) = 8192 (0x2000)
        // Full band [0, 0x8000]: k_band_q15 = 0x8000 (conservation law)
        assertWitness(0, 32768, new int[]{8192, 8192, 8192, 8192}, 4, 0, 32768, 8192);
        // Point mass [32768]: m2 = 32768 (0x8000), k_band over [0, 0x8000] = 32768
        assertWitness(0, 32768, new int[]{32768}, 1, 0, 32768, 32768);
        // Half-half [16384, 16384]: m2 = 2 * 8192 = 16384 (0x4000)
        assertWitness(8192, 16384, new int[]{16384, 16384}, 2, 0, 16384, 16384);
        // Degenerate band tau_min == tau_max: k_band_q15 = 0
        assertWitness(8192, 8192, new int[]{8192, 8192, 8192, 8192}, 0, 0, 0, 8192);
    }

    @Test
    public void klosterWitnessAcceptsSixtyFourProbabilities() {
        int[] probabilities = new int[64];
        for (int index = 0; index < probabilities.length; index++) {
            probabilities[index] = 512;
        }
        // 64 * (512 - 256) = 16384, 64 * ((512^2) >> 15) = 64 * 8 = 512
        assertWitness(256, 1024, probabilities, 64, 0, 16384, 512);
    }

    @Test
    public void klosterWitnessRejectsInvalidThresholdsLengthsAndSums() {
        // tau_min > tau_max -> 0x6984
        assertEquals(0x6984, witnessStatus(8192, 1638, new int[]{22938, 6554, 2621, 655}));
        // out of range thresholds -> 0x6984
        assertEquals(0x6984, witnessStatus(32769, 32769, new int[]{32768}));
        assertEquals(0x6984, witnessStatus(0, 32769, new int[]{32768}));
        // invalid sum (underflow, overflow, wrap-around triple 0x8000) -> 0x6984
        assertEquals(0x6984, witnessStatus(0, 32768, new int[]{16384, 16383}));
        assertEquals(0x6984, witnessStatus(0, 32768, new int[]{32768, 1}));
        assertEquals(0x6984, witnessStatus(0, 32768, new int[]{32768, 32768, 32768}));
        assertEquals(0x6984, witnessStatus(0, 32768, new int[]{32769, -1}));
        // invalid lengths: 0, 4 (no probs), 7 (odd), 134 (65 probs) -> 0x6700
        assertEquals(0x6700, transmit(new CommandAPDU(0x80, 0x03, 0, 0, new byte[0])).getSW());
        assertEquals(0x6700, transmit(new CommandAPDU(0x80, 0x03, 0, 0, new byte[4])).getSW());
        assertEquals(0x6700, transmit(new CommandAPDU(0x80, 0x03, 0, 0, new byte[7])).getSW());
        assertEquals(0x6700, transmit(new CommandAPDU(0x80, 0x03, 0, 0, new byte[134])).getSW());
    }

    @Test
    public void klosterWitnessIsDeterministicAndChecksHeader() {
        byte[] request = witness(1638, 8192, new int[]{22938, 6554, 2621, 655});
        ResponseAPDU first = transmit(new CommandAPDU(0x80, 0x03, 0, 0, request));
        ResponseAPDU second = transmit(new CommandAPDU(0x80, 0x03, 0, 0, request));
        assertEquals(0x9000, first.getSW());
        assertArrayEquals(first.getBytes(), second.getBytes());
        assertEquals(0x6e00, transmit(new CommandAPDU(0x00, 0x03, 0, 0, request)).getSW());
        assertEquals(0x6a86, transmit(new CommandAPDU(0x80, 0x03, 0, 1, request)).getSW());
    }

    @Test
    public void shortOnlySquareQ15MatchesExactReferenceAcrossAllValues() {
        assertEquals(0x8000, ZoeCard.squareQ15((short) 0x8000) & 0xffff);
        assertEquals(0x2000, ZoeCard.squareQ15((short) 0x4000) & 0xffff);
        assertEquals(0x0800, ZoeCard.squareQ15((short) 0x2000) & 0xffff);
        for (int p = 0; p <= 0x8000; p++) {
            int expected = (int) ((((long) p) * ((long) p)) >>> 15);
            int actual = ZoeCard.squareQ15((short) p) & 0xffff;
            assertEquals("mismatch at p=" + p, expected, actual);
        }
    }

    private void assertMeasurement(int tau, int[] probabilities, int accessible) {
        ResponseAPDU response = transmit(new CommandAPDU(0x80, 0x02, 0, 0, measurement(tau, probabilities)));
        assertEquals(0x9000, response.getSW());
        byte[] data = response.getData();
        assertEquals(8, data.length);
        assertEquals(accessible, unsignedShort(data, 0));
        assertEquals(probabilities.length - accessible, unsignedShort(data, 2));
        assertEquals(probabilities.length, unsignedShort(data, 4));
        assertEquals(tau, unsignedShort(data, 6));
    }

    private void assertWitness(
            int tauMin, int tauMax, int[] probabilities,
            int expectedAMin, int expectedAMax, int expectedKBandQ15, int expectedM2Q15) {
        ResponseAPDU response = transmit(new CommandAPDU(0x80, 0x03, 0, 0, witness(tauMin, tauMax, probabilities)));
        assertEquals(0x9000, response.getSW());
        byte[] data = response.getData();
        assertEquals(8, data.length);
        assertEquals(expectedAMin, unsignedShort(data, 0));
        assertEquals(expectedAMax, unsignedShort(data, 2));
        assertEquals(expectedKBandQ15, unsignedShort(data, 4));
        assertEquals(expectedM2Q15, unsignedShort(data, 6));
    }

    private int measurementStatus(int tau, int[] probabilities) {
        return transmit(new CommandAPDU(0x80, 0x02, 0, 0, measurement(tau, probabilities))).getSW();
    }

    private int witnessStatus(int tauMin, int tauMax, int[] probabilities) {
        return transmit(new CommandAPDU(0x80, 0x03, 0, 0, witness(tauMin, tauMax, probabilities))).getSW();
    }

    private ResponseAPDU command(int instruction) {
        return transmit(new CommandAPDU(0x80, instruction, 0, 0));
    }

    private ResponseAPDU transmit(CommandAPDU command) {
        return simulator.transmitCommand(command);
    }

    private static byte[] measurement(int tau, int[] probabilities) {
        byte[] data = new byte[2 + probabilities.length * 2];
        writeShort(data, 0, tau);
        for (int index = 0; index < probabilities.length; index++) {
            writeShort(data, 2 + index * 2, probabilities[index]);
        }
        return data;
    }

    private static byte[] witness(int tauMin, int tauMax, int[] probabilities) {
        byte[] data = new byte[4 + probabilities.length * 2];
        writeShort(data, 0, tauMin);
        writeShort(data, 2, tauMax);
        for (int index = 0; index < probabilities.length; index++) {
            writeShort(data, 4 + index * 2, probabilities[index]);
        }
        return data;
    }

    private static int unsignedShort(byte[] data, int offset) {
        return ((data[offset] & 0xff) << 8) | (data[offset + 1] & 0xff);
    }

    private static void writeShort(byte[] data, int offset, int value) {
        data[offset] = (byte) (value >>> 8);
        data[offset + 1] = (byte) value;
    }
}
