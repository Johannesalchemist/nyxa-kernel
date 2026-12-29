package eu.future24.nyxanative

import android.content.Context
import androidx.activity.ComponentActivity
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import eu.future24.nyxanative.core.*
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config
import java.io.File
import java.security.*
import java.security.spec.ECGenParameterSpec
import java.util.Base64

@RunWith(AndroidJUnit4::class)
@Config(sdk = [34])
class SignedModulesTest {
    @get:Rule val rule = createAndroidComposeRule<ComponentActivity>()
    private fun pair() = KeyPairGenerator.getInstance("EC").apply { initialize(ECGenParameterSpec("secp256r1")) }.generateKeyPair()
    private val owner = pair(); private val stranger = pair()
    private val pub = Base64.getEncoder().encodeToString(owner.public.encoded); private val keys = mapOf("k1" to TrustedKey(pub, setOf("atem", "wald")))
    private lateinit var ctx: Context; private lateinit var dir: File
    @Before fun setUp() {
        ctx = ApplicationProvider.getApplicationContext(); ctx.filesDir.deleteRecursively(); dir = File(ctx.filesDir, "modules")
        ctx.getSharedPreferences("nyxa_studio", 0).edit().clear().putString("language", "de").putBoolean("flag.module.signed", true).commit()
    }
    private fun two(s: String) = JSONObject().put("de", s).put("en", s)
    private fun body(s: String) = JSONObject().put("type", "body").put("text", two(s))
    private fun payload(id: String = "atem", v: Any = 1, text: String = "Text v$v", caps: List<String> = emptyList(), extra: List<JSONObject> = emptyList()) = JSONObject()
        .put("schema", "nyxa-module-v1").put("audience", ModuleEnvelope.AUDIENCE).put("id", id).put("version", v).put("requires", "1.0.0").put("dimension", "LIVING")
        .put("title", two("Atem")).put("capabilities", JSONArray(caps)).put("blocks", JSONArray(listOf(body(text)) + extra))
    private fun seal(p: JSONObject, by: KeyPair = owner, keyId: String = "k1"): ByteArray {
        val s = p.toString(); val sig = Signature.getInstance("SHA256withECDSA").run { initSign(by.private); update(ModuleEnvelope.signedBytes(s)); sign() }
        return JSONObject().put("schema", "nyxa-module-envelope-v1").put("key_id", keyId).put("payload", s).put("sig", Base64.getEncoder().encodeToString(sig)).toString().toByteArray()
    }
    private fun refused(code: String, f: () -> Unit) { try { f() } catch (e: ModuleRefused) { assertEquals(code, e.code); return }; fail("not refused, expected $code") }
    private fun good(s: ModuleStore, v: Int) { s.install(seal(payload(v = v))); s.openForUse("atem"); s.confirm("atem", v) }

    @Test fun onlyTheOwnersUnchangedPackageIsAccepted() {
        val s = ModuleStore(dir, keys)
        refused("signature") { s.install(seal(payload(), by = stranger)) }
        refused("key_unknown") { s.install(seal(payload(), keyId = "k2")) }
        refused("key_unknown") { ModuleStore(dir).install(seal(payload())) }            // shipped key map is empty: nothing is accepted
        val env = JSONObject(String(seal(payload()))); env.put("payload", env.getString("payload").replace("Text v1", "Text vX"))
        refused("signature") { s.install(env.toString().toByteArray()) }
        refused("size") { s.install(ByteArray(ModuleEnvelope.MAX_BYTES + 1) { 32 }) }; refused("malformed") { s.install("{".toByteArray()) }
        assertTrue(s.ids().isEmpty())
    }
    @Test fun aValidSignatureDoesNotWidenWhatAModuleMayDo() {
        val s = ModuleStore(dir, keys); fun p(f: JSONObject.() -> Unit) = seal(payload().apply(f))
        refused("capability") { s.install(seal(payload(caps = listOf("model.sophia-gateway")))) }
        refused("capability_undeclared") { s.install(seal(payload(extra = listOf(JSONObject().put("type", "language").put("label", two("x")))))) }
        refused("block_unknown") { s.install(seal(payload(extra = listOf(JSONObject().put("type", "webview"))))) }
        refused("unknown_field") { s.install(p { put("script", "x") }) }; refused("contract") { s.install(p { put("requires", "2.0.0") }) }
        listOf("../x", "a/b", "A", "").forEach { refused("id") { s.install(seal(payload(id = it))) } }
        listOf<Any>(0, -1, "2", 1.5, 3000000000L).forEach { refused("version") { s.install(seal(payload(v = it))) } }
        refused("audience") { s.install(p { put("audience", "other.app") }) }; refused("key_scope") { s.install(seal(payload(id = "fremd"))) }; refused("version_jump") { s.install(seal(payload(v = Int.MAX_VALUE))) }
        refused("dimension") { s.install(p { put("dimension", "OTHER") }) }
        assertTrue(s.ids().isEmpty())
    }
    @Test fun olderPackagesStayOutEvenAfterRollback() {
        val s = ModuleStore(dir, keys); val v1 = seal(payload(v = 1)); good(s, 1); good(s, 2)
        refused("not_newer") { s.install(v1) }; assertEquals(1, s.rollback("atem").version); refused("not_newer") { s.install(v1) }
        assertEquals(1, ModuleStore(dir, keys).openForUse("atem")!!.spec.version); refused("no_previous") { s.rollback("atem") }
        good(s, 3); assertEquals(3, s.openForUse("atem")!!.spec.version); assertEquals(1, s.rollback("atem").version)
    }
    @Test fun aVersionThatNeverFinishesOpeningIsReplacedByTheLastGoodOne() {
        val s = ModuleStore(dir, keys); good(s, 1); s.install(seal(payload(v = 2)))
        assertEquals(2, s.openForUse("atem")!!.spec.version); assertEquals(2, ModuleStore(dir, keys).openForUse("atem")!!.spec.version)
        assertEquals(1, ModuleStore(dir, keys).openForUse("atem")!!.spec.version)
        val v2 = seal(payload(v = 2)); s.install(v2); assertEquals("a healthy version may return after a fallback", 2, s.openForUse("atem")!!.spec.version); refused("not_newer") { s.install(v2) }
        s.install(seal(payload(v = 3))); s.install(seal(payload(v = 4))); assertEquals("an unconfirmed version is no rollback target", 1, s.rollback("atem").version)
    }
    @Test fun lenientOrDeepJsonIsRefusedBeforeItIsParsed() {
        val s = ModuleStore(dir, keys); val plain = String(seal(payload())); val deep = "[".repeat(60000)
        listOf("{\"a\":x\",b:$deep\"}", "{\"a\":1 \"$deep", "{\"a\" $deep", deep, "{\"a\":$deep", "{'a':$deep", plain + "x", plain + "{}", "/*x*/$plain").forEach { refused("malformed") { s.install(it.toByteArray()) } }; s.install(plain.toByteArray())
    }
    @Test fun aFirstVersionThatWasInterruptedCanBeInstalledAgain() {
        val s = ModuleStore(dir, keys); val v5 = seal(payload(v = 5)); s.install(v5); s.openForUse("atem"); refused("not_newer") { s.install(v5) }; s.openForUse("atem")
        assertNull(s.openForUse("atem")); refused("not_newer") { s.install(seal(payload(v = 4))) }; s.install(v5); assertEquals(5, s.openForUse("atem")!!.spec.version)
    }
    @Test fun oneModulesFailuresAreNotChargedToAnother() {
        val s = ModuleStore(dir, keys); s.install(seal(payload())); s.install(seal(payload(id = "wald"))); repeat(4) { s.openForUse("wald"); s.peek("atem") }
        assertNull(s.openForUse("wald")); assertEquals(1, s.openForUse("atem")!!.spec.version)
    }
    @Test fun storageProblemsAreACodeNotACrash() {
        val blocked = File(ctx.filesDir, "file").apply { writeText("x") }; refused("storage") { ModuleStore(blocked, keys).install(seal(payload())) }
        val s = ModuleStore(dir, keys); good(s, 1); File(dir, "atem/state.json").delete(); refused("state_damaged") { s.install(seal(payload(v = 1))) }; refused("state_damaged") { s.openForUse("atem") }
        val other = File(ctx.filesDir, "m2"); val w = ModuleStore(other, keys); w.install(seal(payload())); File(other, "atem/state.json").run { delete(); mkdirs(); File(this, "x").writeText("") }
        refused("storage") { w.openForUse("atem") }; refused("storage") { w.confirm("atem", 1) }; refused("storage") { w.rollback("atem") }
    }
    @Test fun damagedNotesAreReportedAndKept() {
        val s = ModuleStore(dir, keys); good(s, 1); s.setNote("atem", "ziel", "a"); File(dir, "atem/notes.json").writeText("{"); refused("notes_damaged") { s.note("atem", "ziel") }; refused("notes_damaged") { s.setNote("atem", "ziel", "b") }
        s.setNotesAside("atem"); s.setNote("atem", "ziel", "c"); assertEquals("c", s.note("atem", "ziel")); assertEquals(1, File(dir, "atem").list()!!.count { it.startsWith("notes.damaged-") }); refused("note_too_long") { s.setNote("atem", "ziel", "x".repeat(4001)) }
    }
    @Test fun twoStoreObjectsOnTheSameFilesLoseNothing() {
        good(ModuleStore(dir, keys), 1); listOf("aaa", "bbb").map { k -> Thread { val s = ModuleStore(dir, keys); repeat(100) { s.setNote("atem", "$k-$it", "x") } }.apply { start() } }.forEach { it.join() }
        val s = ModuleStore(dir, keys); assertEquals(200, listOf("aaa", "bbb").sumOf { k -> (0 until 100).count { s.note("atem", "$k-$it") == "x" } })
    }
    @Test fun damageAndWithdrawnKeysAreNoticedAtEveryStart() {
        val s = ModuleStore(dir, keys); good(s, 1); good(s, 2); File(dir, "atem/v2.json").appendText("x"); assertEquals(1, s.openForUse("atem")!!.spec.version)
        assertNull(ModuleStore(dir, emptyMap()).openForUse("atem"))
        assertNull("a key that may no longer sign this module", ModuleStore(dir, mapOf("k1" to TrustedKey(pub, setOf("wald")))).openForUse("atem"))
        File(dir, "atem/state.json").writeText("{"); refused("state_damaged") { s.install(seal(payload(v = 9))) }
    }
    @Test fun anUnreadableVersionNeverReplacesTheLastGoodOne() {
        val s = ModuleStore(dir, keys); good(s, 1); good(s, 2); File(dir, "atem/v2.json").writeText("x"); s.install(seal(payload(v = 3))); repeat(2) { s.openForUse("atem") }
        assertEquals(1, s.openForUse("atem")!!.spec.version)
    }
    @Test fun aPackageMovedToAnotherVersionOrModuleIsNotUsed() {
        val s = ModuleStore(dir, keys); good(s, 1); good(s, 2); File(dir, "atem/v1.json").copyTo(File(dir, "atem/v2.json"), overwrite = true)
        assertEquals("falls back, does not run v1 as v2", 1, s.openForUse("atem")!!.spec.version)
        File(dir, "other").mkdirs(); File(dir, "atem").listFiles()!!.forEach { it.copyTo(File(dir, "other/${it.name}"), true) }; assertNull(s.openForUse("other"))
    }
    @Test fun notesSurviveUpdateAndRollbackAndStaySeparate() {
        val s = ModuleStore(dir, keys); good(s, 1); s.install(seal(payload(id = "wald"))); s.setNote("atem", "ziel", "ruhig"); good(s, 2)
        assertEquals("ruhig", s.note("atem", "ziel")); s.rollback("atem"); assertEquals("ruhig", s.note("atem", "ziel")); assertEquals("", s.note("wald", "ziel"))
        refused("id") { s.setNote("../atem", "ziel", "x") }
    }
    /** The acceptance case: same installed app, offline, module v1 -> v2 -> back to v1. */
    @Test fun moduleChangesWithoutANewAppAndOffline() {
        val base = createHost(ctx)
        val host = AppHost(ctx, base.capabilities, base.flags, base.events, base.connectivity, base.chat, base.files, base.models, ModuleStore(dir, keys))
        host.connectivity.online = false; val registry = FeatureRegistry(Modules.builtIn()); activate(host, registry)
        listOf(1, 2).forEach { host.files.importStream("atem-$it.nyxamodule", seal(payload(v = it, text = "Inhalt $it", caps = listOf("module.notes"), extra = listOf(JSONObject().put("type", "note").put("key", "ziel").put("label", two("Ziel"))))).inputStream()) }
        host.files.importStream("fremd.nyxamodule", seal(payload(v = 7, text = "Fremd"), by = stranger).inputStream()); host.files.refresh()
        rule.setContent { NyxaStudioApp(host, registry) }
        rule.waitUntil(8000) { rule.onAllNodesWithTag("page.dashboard").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithTag("nav.module.signed").performScrollTo().performClick()
        fun tap(tag: String) { rule.waitUntil(8000) { rule.onAllNodesWithTag(tag).fetchSemanticsNodes().isNotEmpty() }; rule.onNodeWithTag(tag).performScrollTo().performClick() }
        fun see(text: String) = rule.waitUntil(8000) { rule.onAllNodesWithText(text).fetchSemanticsNodes().isNotEmpty() }
        tap("signed.install.fremd.nyxamodule"); see("Abgelehnt: signature")
        tap("signed.install.atem-1.nyxamodule"); see("Inhalt 1")
        rule.waitUntil(8000) { runCatching { rule.onNodeWithTag("signed.note.ziel").assertIsEnabled() }.isSuccess }
        rule.onNodeWithTag("signed.note.ziel").performScrollTo().performTextInput("ruhig"); see("ruhig")
        tap("signed.install.atem-2.nyxamodule"); see("Inhalt 2"); rule.onNodeWithText("Inhalt 1").assertDoesNotExist(); see("ruhig")
        tap("signed.rollback.atem"); see("Inhalt 1"); rule.onNodeWithText("Inhalt 2").assertDoesNotExist(); see("ruhig")
    }
}
