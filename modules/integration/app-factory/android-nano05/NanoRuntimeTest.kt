package eu.future24.nyxanative

import eu.future24.nyxanative.core.*
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import java.io.File
import java.nio.file.Files

/** Nano.05 pure-Kotlin interpreter: parity with the Python reference, failure cases, slot integration, cost. */
@org.junit.runner.RunWith(androidx.test.ext.junit.runners.AndroidJUnit4::class)
@org.robolectric.annotation.Config(sdk = [34])
class NanoRuntimeTest {
    private fun res(n: String) = javaClass.classLoader!!.getResourceAsStream("nano05/$n")!!.readBytes()
    private fun tmp(bytes: ByteArray): File = Files.createTempFile("nano", ".bin").toFile().also { it.writeBytes(bytes) }
    private fun model(): NanoLanguageModel =
        (NanoBundle.load(tmp(res("bundle.bin")), "nano.05.language") as NanoBundle.Load.Ok).model
    private fun err(b: ByteArray, slot: String? = "nano.05.language") = (NanoBundle.load(tmp(b), slot) as NanoBundle.Load.Err).code

    @Test fun referenceParityAllCases() {
        val ref = JSONObject(String(res("reference.json"), Charsets.UTF_8))
        val m = model(); assertEquals(ref.getString("weights_sha256"), m.weightsSha256)
        val cs = ref.getJSONArray("cases"); var ref36 = 0; var ok36 = 0
        for (i in 0 until cs.length()) {
            val c = cs.getJSONObject(i); val text = c.getString("text"); val r = m.infer(text)
            if (text.isBlank()) { assertNull(r.lang); assertEquals("blank", r.abstainReason); continue }
            assertEquals("lang for '$text'", c.getString("lang"), r.lang)
            assertEquals("margin for '$text'", c.getDouble("margin"), r.margin, 1e-12)
            if (!c.isNull("expect")) { ref36++; if (r.lang == c.getString("expect")) ok36++ }
        }
        assertEquals(36, ref36); assertEquals(36, ok36)
    }

    @Test fun minMarginAbstains() {
        val r = model().infer("hello world", 1000.0)
        assertNull(r.lang); assertEquals("below_margin", r.abstainReason)
    }

    @Test fun rejectsBrokenBundles() {
        assertEquals("missing", (NanoBundle.load(File("/nonexistent/x.bin"), null) as NanoBundle.Load.Err).code)
        assertEquals("empty", err(ByteArray(0)))
        assertEquals("malformed", err("not json".toByteArray()))
        val good = JSONObject(String(res("bundle.bin"), Charsets.UTF_8))
        assertEquals("schema", err(JSONObject(good.toString()).put("schema", "x").toString().toByteArray()))
        // one changed byte in the weights text must break the hash binding
        val w = good.getString("weights")
        assertEquals("hash_mismatch", err(JSONObject(good.toString()).put("weights", w.replaceFirst("0", "1")).toString().toByteArray()))
        assertEquals("slot_mismatch", err(res("bundle.bin"), "nano.02.sentiment"))
        // consistent hash but unusable weights
        val bad = "{\"langs\":[\"en\"],\"logp\":{},\"unk\":{}}"
        val man = JSONObject(good.getJSONObject("manifest").toString())
        man.getJSONObject("files").put("weights.json", NanoBundle.sha256(bad.toByteArray()))
        assertEquals("bad_weights", err(JSONObject().put("schema", NanoBundle.SCHEMA).put("manifest", man).put("weights", bad).toString().toByteArray()))
    }

    @Test fun slotRegistryBindsOnlyVerifiedBundle() {
        val dir = Files.createTempDirectory("nano").toFile()
        File(dir, "nano.05.language.bin").writeBytes(res("bundle.bin"))
        File(dir, "nano.01.intent.bin").writeBytes(byteArrayOf(1))
        val reg = CapabilityRegistry(); NanoSlots.register(reg, dir)
        val c = reg["nano.05.language"]!!
        assertEquals(CapabilityState.DEGRADED, c.state)   // never AVAILABLE: DEV artefact, not qualified
        assertTrue(c.detail, c.detail.contains("DEV artefact") && c.detail.contains("NO-GO"))
        assertEquals("weights present, runtime not yet bound", reg["nano.01.intent"]!!.detail)
        assertEquals("en", NanoSlots.language(dir, "hello world and the good friend")!!.lang)
        File(dir, "nano.05.language.bin").writeBytes(res("bundle.bin").also { it[it.size / 2] = (it[it.size / 2] + 1).toByte() })
        val reg2 = CapabilityRegistry(); NanoSlots.register(reg2, dir)
        assertEquals(CapabilityState.UNAVAILABLE, reg2["nano.05.language"]!!.state)
        assertNull(NanoSlots.language(dir, "hello"))
    }

    @Test fun costIsSmallAndDeterministic() {
        val rt = Runtime.getRuntime(); System.gc(); val h0 = rt.totalMemory() - rt.freeMemory()
        val t0 = System.nanoTime(); val m = model(); val tLoad = (System.nanoTime() - t0) / 1e6
        val h1 = rt.totalMemory() - rt.freeMemory()
        val text = "the quick brown fox jumps over the lazy dog und das ist gut"
        val a = m.infer(text); val t1 = System.nanoTime(); repeat(1000) { assertEquals(a, m.infer(text)) }
        val per = (System.nanoTime() - t1) / 1e6 / 1000
        println("NANO05_COST load_ms=%.1f heap_delta_mib=%.1f infer_ms=%.3f".format(tLoad, (h1 - h0) / 1048576.0, per))
        assertTrue("load too slow: $tLoad", tLoad < 5000); assertTrue("infer too slow: $per", per < 50)
    }

    @Test fun describeNeverClaimsQualification() {
        assertTrue(NanoSlots.describe(null).contains("not bound"))
        assertTrue(NanoSlots.describe(NanoResult(null, 0.0, "blank")).contains("abstain"))
        val d = NanoSlots.describe(model().infer("hello world and the good friend"))
        assertTrue(d, d.startsWith("en") && d.contains("not qualified"))
    }

    @Test fun debugAssetInstallsVerifiedBundleOnce() {
        val ctx = androidx.test.core.app.ApplicationProvider.getApplicationContext<android.content.Context>()
        val dir = Files.createTempDirectory("nano").toFile()
        NanoSlots.installDevAssets(ctx, dir)                       // debug unit-test variant carries src/debug/assets
        val f = File(dir, "nano.05.language.bin"); assertTrue(f.isFile)
        assertTrue(NanoBundle.load(f, NanoSlots.LANGUAGE_ID) is NanoBundle.Load.Ok)
        f.writeBytes(byteArrayOf(7)); NanoSlots.installDevAssets(ctx, dir)
        assertEquals(1L, f.length())                                // never overwrites an existing slot file
    }
}
