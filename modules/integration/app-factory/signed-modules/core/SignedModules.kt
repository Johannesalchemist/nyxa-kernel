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
    /** key id -> X.509 P-256 public key (base64). Empty until the owner decides who signs; an empty map accepts nothing. */
    val trusted: Map<String, String> = emptyMap()
}

enum class Dimension { FUNCTIONAL, CREATIVE, LIVING, PLANETARY, RELATIONAL, EXPLORATORY }

data class Bilingual(val de: String, val en: String) { fun pick(language: String) = if (language == "de") de else en }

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
    fun open(raw: ByteArray, keys: Map<String, String>): ModuleSpec {
        if (raw.isEmpty() || raw.size > MAX_BYTES) no("size")
        return try {
            val env = JSONObject(String(raw, Charsets.UTF_8)); env.only("schema", "key_id", "payload", "sig")
            if (env.str("schema") != ENVELOPE) no("schema")
            val key = keys[env.str("key_id")] ?: no("key_unknown"); val payload = env.str("payload")
            if (!verify(key, payload, env.str("sig"))) no("signature")
            parse(JSONObject(payload))
        } catch (e: ModuleRefused) { throw e } catch (e: Exception) { no("malformed") }
    }
    private fun verify(key: String, payload: String, sig: String): Boolean = try {
        val pub = KeyFactory.getInstance("EC").generatePublic(X509EncodedKeySpec(Base64.getDecoder().decode(key)))
        Signature.getInstance("SHA256withECDSA").run { initVerify(pub); update(signedBytes(payload)); verify(Base64.getDecoder().decode(sig)) }
    } catch (e: Exception) { false }

    private fun parse(p: JSONObject): ModuleSpec {
        p.only("schema", "id", "version", "requires", "dimension", "title", "capabilities", "blocks")
        if (p.str("schema") != PAYLOAD) no("schema")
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
 * A new version runs on trial until [confirm]; if it is opened twice without confirming, the previous version comes back by itself.
 * Every load verifies the signature again, so a changed file or a withdrawn key takes effect without an update.
 */
class ModuleStore(private val dir: File?, private val keys: Map<String, String> = ModuleKeys.trusted) {
    data class State(val active: Int, val previous: Int, val floor: Int, val trial: Int)
    data class Entry(val spec: ModuleSpec, val canRollBack: Boolean, val onTrial: Boolean)

    private fun home(id: String): File { if (!ModuleEnvelope.ID.matches(id)) throw ModuleRefused("id"); return File(dir ?: throw ModuleRefused("no_storage"), id) }
    private fun pack(id: String, v: Int) = File(home(id), "v$v.json")
    private fun publish(target: File, bytes: ByteArray) {
        val tmp = File.createTempFile("part-", ".tmp", target.parentFile)
        try {
            java.io.FileOutputStream(tmp).use { it.write(bytes); it.fd.sync() }
            java.nio.file.Files.move(tmp.toPath(), target.toPath(), java.nio.file.StandardCopyOption.ATOMIC_MOVE, java.nio.file.StandardCopyOption.REPLACE_EXISTING)
        } finally { tmp.delete() }
    }
    /** null = nothing installed. An unreadable pointer is an error: treating it as "new" would drop the downgrade protection. */
    private fun state(id: String): State? {
        val f = File(home(id), "state.json"); if (!f.exists()) return null
        return try { JSONObject(f.readText()).let { State(it.getInt("active"), it.getInt("previous"), it.getInt("floor"), it.getInt("trial")) } } catch (e: Exception) { throw ModuleRefused("state_damaged") }
    }
    private fun save(id: String, s: State) = publish(File(home(id), "state.json"),
        JSONObject().put("active", s.active).put("previous", s.previous).put("floor", s.floor).put("trial", s.trial).toString().toByteArray())
    private fun read(id: String, v: Int): ModuleSpec? = try {
        if (v < 1) null else pack(id, v).takeIf { it.length() in 1..ModuleEnvelope.MAX_BYTES.toLong() }?.let { ModuleEnvelope.open(it.readBytes(), keys) }?.takeIf { it.id == id && it.version == v }
    } catch (e: ModuleRefused) { null } catch (e: java.io.IOException) { null }

    @Synchronized fun install(raw: ByteArray): ModuleSpec {
        val spec = ModuleEnvelope.open(raw, keys); val old = state(spec.id)
        if (old != null && spec.version <= old.floor) throw ModuleRefused("not_newer")
        try {
            home(spec.id).mkdirs(); publish(pack(spec.id, spec.version), raw)
            // Only a version that ran is a rollback target; replacing an unconfirmed trial keeps the last good one.
            val good = when { old == null -> 0; old.trial == 0 -> old.active; else -> old.previous }
            save(spec.id, State(spec.version, good, spec.version, 1))
            home(spec.id).listFiles()?.filter { it.name.startsWith("v") && it != pack(spec.id, spec.version) && it != pack(spec.id, good) }?.forEach { it.delete() }
        } catch (e: java.io.IOException) { throw ModuleRefused("storage") }
        return spec
    }
    /** Called when a module is about to be shown. Counts trial starts and falls back to the last good version. null = nothing usable. */
    @Synchronized fun openForUse(id: String): Entry? {
        var s = state(id) ?: return null
        if (s.trial > 2 || read(id, s.active) == null) {
            if (read(id, s.previous) == null) return null
            s = State(s.previous, 0, s.floor, 0); save(id, s)
        }
        val spec = read(id, s.active) ?: return null
        if (s.trial > 0) save(id, s.copy(trial = s.trial + 1))
        return Entry(spec, read(id, s.previous) != null, s.trial > 0)
    }
    @Synchronized fun confirm(id: String, version: Int) { state(id)?.let { if (it.active == version && it.trial > 0) save(id, it.copy(trial = 0)) } }
    @Synchronized fun rollback(id: String): ModuleSpec {
        val s = state(id) ?: throw ModuleRefused("not_installed"); val spec = read(id, s.previous) ?: throw ModuleRefused("no_previous")
        save(id, State(s.previous, 0, s.floor, 0)); return spec
    }
    fun ids(): List<String> = dir?.listFiles()?.filter { it.isDirectory && ModuleEnvelope.ID.matches(it.name) }?.map { it.name }?.sorted().orEmpty()

    // Learned or entered state is kept per module and survives update and rollback; one module cannot name another module's file.
    private fun notes(id: String) = File(home(id), "notes.json")
    @Synchronized fun note(id: String, key: String): String = try { JSONObject(notes(id).readText()).optString(key, "") } catch (e: Exception) { "" }
    @Synchronized fun setNote(id: String, key: String, value: String) {
        if (!ModuleEnvelope.ID.matches(key)) throw ModuleRefused("id")
        val f = notes(id); val o = if (f.exists()) try { JSONObject(f.readText()) } catch (e: Exception) { throw ModuleRefused("notes_damaged") } else JSONObject()
        publish(f, o.put(key, value.take(4000)).toString().toByteArray())
    }
}
