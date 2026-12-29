package eu.future24.nyxanative.core

import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.security.KeyFactory
import java.security.Signature
import java.security.spec.X509EncodedKeySpec
import java.util.Base64

/**
 * Signed, versioned feature modules without a new APK (NYXA-MCP-REPAIR-ARCH-01).
 * A module is DATA, never code: a signed description of screens that native Compose blocks render. Nothing is ever class-loaded or evaluated.
 * Trust: envelope {"schema","key_id","payload"(text),"sig"} is checked with a key pinned in the APK BEFORE the payload is parsed.
 * A module gets no rights: it can only name capabilities from [GRANTABLE], and unknown blocks or fields refuse the whole module.
 */
object ModuleKeys {
    /** Empty until the owner decides who signs; an empty map accepts nothing. A replaced key needs re-signed packages with a higher version. */
    val trusted: Map<String, TrustedKey> = emptyMap()
}

enum class Dimension { FUNCTIONAL, CREATIVE, LIVING, PLANETARY, RELATIONAL, EXPLORATORY }

data class Bilingual(val de: String, val en: String) { fun pick(language: String) = if (language == "de") de else en }

/** X.509 P-256 public key (base64) and the only module ids it may sign. */
data class TrustedKey(val publicKey: String, val modules: Set<String>)

sealed class Block {
    data class Heading(val text: Bilingual) : Block()
    data class Body(val text: Bilingual) : Block()
    data class Status(val capability: String) : Block()
    data class LanguageProbe(val label: Bilingual) : Block()
    data class Note(val key: String, val label: Bilingual) : Block()
}

data class ModuleSpec(val id: String, val version: Int, val requires: ContractVersion, val dimension: Dimension,
                      val title: Bilingual, val capabilities: Set<String>, val blocks: List<Block>)

class ModuleRefused(val code: String) : Exception(code)

object ModuleEnvelope {
    const val ENVELOPE = "nyxa-module-envelope-v1"
    const val PAYLOAD = "nyxa-module-v1"
    const val MAX_BYTES = 64 * 1024
    /** Packages are made for exactly this app. */
    const val AUDIENCE = "eu.future24.nyxanative.studio"
    private const val MAX_DEPTH = 8
    val ID = Regex("^[a-z][a-z0-9-]{2,39}$")
    /** Read-only on-device capabilities. No network, no model with an effect, no mailbox. */
    val GRANTABLE = setOf(NanoSlots.LANGUAGE_ID, "module.notes")

    fun signedBytes(payload: String) = (PAYLOAD + "\n" + payload).toByteArray(Charsets.UTF_8)
    private fun no(code: String): Nothing = throw ModuleRefused(code)
    private fun JSONObject.only(vararg k: String) { keys().forEach { if (it !in k) no("unknown_field") } }
    private fun JSONObject.str(k: String) = opt(k) as? String ?: no("malformed")
    private fun JSONObject.obj(k: String) = opt(k) as? JSONObject ?: no("malformed")
    private fun JSONObject.arr(k: String) = opt(k) as? JSONArray ?: no("malformed")
    private fun text(o: JSONObject, max: Int = 2000): Bilingual {
        o.only("de", "en"); val b = Bilingual(o.str("de"), o.str("en"))
        if (b.de.isBlank() || b.en.isBlank() || b.de.length > max || b.en.length > max) no("text"); return b
    }

    /** Signature first, then parse. Throws [ModuleRefused] with a stable code; never returns a partly valid module. */
    fun open(raw: ByteArray, keys: Map<String, TrustedKey>): ModuleSpec {
        if (raw.isEmpty() || raw.size > MAX_BYTES) no("size")
        return try {
            val env = strict(String(raw, Charsets.UTF_8)); env.only("schema", "key_id", "payload", "sig")
            if (env.str("schema") != ENVELOPE) no("schema")
            val key = keys[env.str("key_id")] ?: no("key_unknown"); val payload = env.str("payload")
            if (!verify(key.publicKey, payload, env.str("sig"))) no("signature")
            parse(strict(payload)).also { if (it.id !in key.modules) no("key_scope") }
        } catch (e: ModuleRefused) { throw e } catch (e: Exception) { no("malformed") }
    }
    /**
     * org.json is lenient (comments, single quotes, text after the end) and recursive: 64 KB of "[" overflow the stack BEFORE any signature check.
     * So the shape is checked first: one object, bounded depth, only plain JSON characters outside strings, nothing after it.
     */
    private fun strict(s: String): JSONObject {
        var depth = 0; var inString = false; var escaped = false; var ended = false
        var last = ' '   // last token: a structural character, '"' = string, 'a' = number or word. A quote inside a bare word (x") would let org.json and this scanner disagree.
        for (c in s) {
            if (inString) { if (escaped) escaped = false else if (c == '\\') escaped = true else if (c == '"') { inString = false; last = '"' }; continue }
            if (c == ' ' || c == '\n' || c == '\r' || c == '\t') { if (last == 'a') last = 'b'; continue }
            if (ended || (depth == 0 && c != '{')) no("malformed")
            val valueMayStart = last in "[,:"
            when (c) {
                '{', '[' -> { if ((depth > 0 && !valueMayStart) || ++depth > MAX_DEPTH) no("malformed"); last = c }
                '}', ']' -> { if (--depth == 0) ended = true; last = c }
                '"' -> { if (!valueMayStart && last != '{') no("malformed"); inString = true }
                ',', ':' -> last = c
                else -> { if (!(c in "-+." || c in '0'..'9' || c in 'a'..'z' || c in 'A'..'Z') || !(valueMayStart || last == 'a')) no("malformed"); last = 'a' }
            }
        }
        if (!ended) no("malformed"); return JSONObject(s)
    }
    private fun verify(key: String, payload: String, sig: String): Boolean = try {
        val pub = KeyFactory.getInstance("EC").generatePublic(X509EncodedKeySpec(Base64.getDecoder().decode(key)))
        Signature.getInstance("SHA256withECDSA").run { initVerify(pub); update(signedBytes(payload)); verify(Base64.getDecoder().decode(sig)) }
    } catch (e: Exception) { false }

    private fun parse(p: JSONObject): ModuleSpec {
        p.only("schema", "audience", "id", "version", "requires", "dimension", "title", "capabilities", "blocks")
        if (p.str("schema") != PAYLOAD) no("schema")
        if (p.str("audience") != AUDIENCE) no("audience")
        val id = p.str("id"); if (!ID.matches(id)) no("id")
        val version = p.opt("version") as? Int ?: no("version"); if (version < 1) no("version")
        val requires = ContractVersion.parse(p.str("requires")); if (!Contracts.FEATURE_MODULE.satisfies(requires)) no("contract")
        val dimension = Dimension.entries.firstOrNull { it.name == p.str("dimension") } ?: no("dimension")
        val caps = p.arr("capabilities").let { a -> List(a.length()) { a.opt(it) as? String ?: no("malformed") } }.toSet()
        if (!GRANTABLE.containsAll(caps)) no("capability")
        val blocks = p.arr("blocks").let { a -> if (a.length() !in 1..40) no("blocks"); List(a.length()) { block(a.opt(it) as? JSONObject ?: no("malformed"), caps) } }
        return ModuleSpec(id, version, requires, dimension, text(p.obj("title"), 60), caps, blocks)
    }
    private fun block(b: JSONObject, caps: Set<String>): Block {
        fun need(c: String) { if (c !in caps) no("capability_undeclared") }
        return when (b.str("type")) {
            "heading" -> { b.only("type", "text"); Block.Heading(text(b.obj("text"), 120)) }
            "body" -> { b.only("type", "text"); Block.Body(text(b.obj("text"))) }
            "status" -> { b.only("type", "capability"); val c = b.str("capability"); need(c); Block.Status(c) }
            "language" -> { b.only("type", "label"); need(NanoSlots.LANGUAGE_ID); Block.LanguageProbe(text(b.obj("label"), 120)) }
            "note" -> { b.only("type", "key", "label"); need("module.notes"); val k = b.str("key"); if (!ID.matches(k)) no("id"); Block.Note(k, text(b.obj("label"), 120)) }
            else -> no("block_unknown")
        }
    }
}

/**
 * On-device module store. `<dir>/<id>/v<N>.json` are immutable packages, `state.json` is the only pointer {active, previous, floor, trial}
 * and is replaced by one atomic rename. A replayed or older package is refused by `floor`, which rollback never lowers.
 * A new version runs on trial until [confirm]. Only the module that is really opened is counted; opened twice without confirming, the last good
 * version comes back. The highest known version may then be installed again, otherwise one interrupted start would lose it for good.
 * Every load verifies the signature again. Every storage problem is a [ModuleRefused] with a code, never another exception.
 * Not covered: a damaged state.json has no repair in the app (code state_damaged); version numbers start at 1..1000; device-to-device transfer may copy old state; power loss may lose the last rename (no directory fsync); a module confirmed once has no crash protection any more.
 */
class ModuleStore(private val dir: File?, private val keys: Map<String, TrustedKey> = ModuleKeys.trusted) {
    data class State(val active: Int, val previous: Int, val floor: Int, val trial: Int)
    data class Entry(val spec: ModuleSpec, val canRollBack: Boolean, val onTrial: Boolean)
    companion object {
        private val LOCK = Any()              // one per process: a recreated activity has its own store object on the same files
        const val MAX_STEP = 1000             // a version signed far too high by mistake would block the id for ever
        const val MAX_NOTE = 4000
        private const val TRIES = 2
    }
    private fun <T> locked(f: () -> T): T = synchronized(LOCK) { try { f() } catch (e: java.io.IOException) { throw ModuleRefused("storage") } catch (e: SecurityException) { throw ModuleRefused("storage") } }

    private fun home(id: String): File { if (!ModuleEnvelope.ID.matches(id)) throw ModuleRefused("id"); return File(dir ?: throw ModuleRefused("no_storage"), id) }
    private fun pack(id: String, v: Int) = File(home(id), "v$v.json")
    private fun publish(target: File, bytes: ByteArray) {
        val tmp = File.createTempFile("part-", ".tmp", target.parentFile)
        try {
            java.io.FileOutputStream(tmp).use { it.write(bytes); it.fd.sync() }
            java.nio.file.Files.move(tmp.toPath(), target.toPath(), java.nio.file.StandardCopyOption.ATOMIC_MOVE, java.nio.file.StandardCopyOption.REPLACE_EXISTING)
        } finally { tmp.delete() }
    }
    /** null = nothing installed. A damaged pointer, or packages without one, is an error: treating it as "new" would drop the downgrade protection. */
    private fun state(id: String): State? {
        val f = File(home(id), "state.json")
        if (!f.exists()) { if (home(id).list()?.any { it.startsWith("v") } == true) throw ModuleRefused("state_damaged"); return null }
        val text = f.readText()
        return try { JSONObject(text).let { State(it.getInt("active"), it.getInt("previous"), it.getInt("floor"), it.getInt("trial")) } } catch (e: org.json.JSONException) { throw ModuleRefused("state_damaged") }
    }
    private fun save(id: String, s: State) = publish(File(home(id), "state.json"),
        JSONObject().put("active", s.active).put("previous", s.previous).put("floor", s.floor).put("trial", s.trial).toString().toByteArray())
    private fun read(id: String, v: Int): ModuleSpec? = try {
        if (v < 1) null else pack(id, v).takeIf { it.length() in 1..ModuleEnvelope.MAX_BYTES.toLong() }?.let { ModuleEnvelope.open(it.readBytes(), keys) }?.takeIf { it.id == id && it.version == v }
    } catch (e: ModuleRefused) { null }
    private fun activeRuns(id: String, s: State) = s.trial <= TRIES && read(id, s.active) != null

    fun install(raw: ByteArray): ModuleSpec = locked {
        val spec = ModuleEnvelope.open(raw, keys); val id = spec.id; val old = state(id) ?: State(0, 0, 0, 0)
        // The highest known version may come back if it is not the one running (after a fallback or rollback). Below the floor never.
        if (spec.version < old.floor || (spec.version == old.floor && old.active == old.floor && activeRuns(id, old))) throw ModuleRefused("not_newer")
        if (spec.version - old.floor > MAX_STEP) throw ModuleRefused("version_jump")
        if (!home(id).isDirectory && !home(id).mkdirs()) throw ModuleRefused("storage")
        home(id).listFiles()?.filter { it.name.startsWith("part-") }?.forEach { it.delete() }
        if (old.floor == 0) save(id, old)                       // pointer first, so packages without a pointer always mean damage
        publish(pack(id, spec.version), raw)
        // Only a version that ran AND can still be read is a rollback target; otherwise the last good one stays.
        val good = (if (old.trial == 0 && read(id, old.active) != null) old.active else old.previous).let { if (it == spec.version) 0 else it }
        save(id, State(spec.version, good, spec.version, 1))
        home(id).listFiles()?.filter { it.name.startsWith("v") && it != pack(id, spec.version) && it != pack(id, good) }?.forEach { it.delete() }
        spec
    }
    /** Called when ONE module is about to be shown. Counts trial starts and falls back to the last good version. null = nothing usable. */
    fun openForUse(id: String): Entry? = locked {
        var s = state(id) ?: return@locked null
        if (!activeRuns(id, s)) {
            if (read(id, s.previous) == null) return@locked null
            s = State(s.previous, 0, s.floor, 0); save(id, s)
        }
        val spec = read(id, s.active) ?: return@locked null
        if (s.trial > 0) save(id, s.copy(trial = s.trial + 1))
        Entry(spec, read(id, s.previous) != null, s.trial > 0)
    }
    /** For the list. Changes nothing and counts nothing. */
    fun peek(id: String): ModuleSpec? = locked { state(id)?.let { if (activeRuns(id, it)) read(id, it.active) else read(id, it.previous) } }
    fun confirm(id: String, version: Int): Unit = locked { state(id)?.let { if (it.active == version && it.trial > 0) save(id, it.copy(trial = 0)) }; Unit }
    fun rollback(id: String): ModuleSpec = locked {
        val s = state(id) ?: throw ModuleRefused("not_installed"); val spec = read(id, s.previous) ?: throw ModuleRefused("no_previous")
        save(id, State(s.previous, 0, s.floor, 0)); spec
    }
    fun ids(): List<String> = dir?.listFiles()?.filter { it.isDirectory && ModuleEnvelope.ID.matches(it.name) }?.map { it.name }?.sorted().orEmpty()

    // Entered state is kept per module and survives update and rollback; one module cannot name another module's file.
    private fun notes(id: String): JSONObject {
        val f = File(home(id), "notes.json"); if (!f.exists()) return JSONObject()
        val text = f.readText(); return try { JSONObject(text) } catch (e: org.json.JSONException) { throw ModuleRefused("notes_damaged") }
    }
    fun note(id: String, key: String): String = locked { notes(id).optString(key, "") }
    fun setNote(id: String, key: String, value: String): Unit = locked {
        if (!ModuleEnvelope.ID.matches(key)) throw ModuleRefused("id"); if (value.length > MAX_NOTE) throw ModuleRefused("note_too_long")
        publish(File(home(id), "notes.json"), notes(id).put(key, value).toString().toByteArray())
    }
    /** Sets a damaged notes file aside (it is kept) so that new notes can be written. */
    fun setNotesAside(id: String): Unit = locked {
        val damaged = try { notes(id); false } catch (e: ModuleRefused) { if (e.code != "notes_damaged") throw e; true }
        if (damaged) { java.nio.file.Files.move(File(home(id), "notes.json").toPath(), File(home(id), "notes.damaged-${System.currentTimeMillis()}.json").toPath()) }
    }
}
