package eu.future24.nyxanative.core

import org.json.JSONObject
import java.io.File
import java.math.BigDecimal
import java.math.RoundingMode
import java.security.MessageDigest

/**
 * Pure-Kotlin interpreter for the `nyxa-nano-artifact-v0` language-id artefact (Nano.05).
 * No ML runtime, no network. Bundle = one file `nano/<slot-id>.bin`:
 * {"schema":"nyxa-nano-bundle-v0","manifest":{..},"weights":"<weights.json text>"};
 * the weights text is bound by SHA-256 to manifest.files["weights.json"] before it is parsed.
 * Status: DEV artefact. Loading it never implies qualification or production release.
 */
object NanoBundle {
    const val SCHEMA = "nyxa-nano-bundle-v0"
    const val MAX_BYTES = 4L * 1024 * 1024

    sealed class Load {
        data class Ok(val model: NanoLanguageModel) : Load()
        data class Err(val code: String) : Load()
    }

    fun sha256(b: ByteArray): String = MessageDigest.getInstance("SHA-256").digest(b).joinToString("") { "%02x".format(it) }

    fun load(file: File?, expectedSlot: String? = null): Load {
        if (file == null || !file.isFile) return Load.Err("missing")
        if (file.length() == 0L) return Load.Err("empty")
        if (file.length() > MAX_BYTES) return Load.Err("too_large")
        val root = try { JSONObject(file.readText(Charsets.UTF_8)) } catch (e: Exception) { return Load.Err("malformed") }
        if (root.optString("schema") != SCHEMA) return Load.Err("schema")
        val man = root.optJSONObject("manifest") ?: return Load.Err("malformed")
        val wtxt = root.optString("weights", "")
        if (wtxt.isEmpty()) return Load.Err("malformed")
        if (expectedSlot != null && !expectedSlot.startsWith(man.optString("slot") + ".")) return Load.Err("slot_mismatch")
        val want = man.optJSONObject("files")?.optString("weights.json", "") ?: ""
        val got = sha256(wtxt.toByteArray(Charsets.UTF_8))
        if (want.length != 64 || want != got) return Load.Err("hash_mismatch")
        return try {
            val w = JSONObject(wtxt)
            val langs = w.getJSONArray("langs").let { a -> List(a.length()) { a.getString(it) } }
            if (langs.size < 2 || langs.toSet().size != langs.size) return Load.Err("bad_weights")
            val logp = HashMap<String, Map<String, Double>>(); val unk = HashMap<String, Double>()
            for (l in langs) {
                val o = w.getJSONObject("logp").getJSONObject(l); val m = HashMap<String, Double>(o.length() * 2)
                for (k in o.keys()) m[k] = o.getDouble(k)
                logp[l] = m; unk[l] = w.getJSONObject("unk").getDouble(l)
            }
            Load.Ok(NanoLanguageModel(man.optString("name"), got, langs, logp, unk))
        } catch (e: Exception) { Load.Err("bad_weights") }
    }
}

data class NanoResult(val lang: String?, val margin: Double, val abstainReason: String? = null)

class NanoLanguageModel internal constructor(
    val name: String, val weightsSha256: String, val langs: List<String>,
    private val logp: Map<String, Map<String, Double>>, private val unk: Map<String, Double>,
) {
    /** Character 1-3-grams over code points of " text " (lower-cased), identical to the Python reference. */
    internal fun grams(text: String): List<String> {
        val cps = (" " + text.lowercase(java.util.Locale.ROOT) + " ").codePoints().toArray()
        val out = ArrayList<String>(cps.size * 3)
        for (n in 1..3) for (i in 0..cps.size - n) out.add(String(cps, i, n))
        return out
    }

    /** Blank input abstains (reason "blank"); otherwise identical to the reference `infer`. */
    fun infer(text: String, minMargin: Double = 0.0): NanoResult {
        if (text.isBlank()) return NanoResult(null, 0.0, "blank")
        val g = grams(text)
        val sc = langs.associateWith { l -> var s = 0.0; val t = logp.getValue(l); val u = unk.getValue(l); for (x in g) s += t[x] ?: u; s }
        val b = langs.sortedByDescending { sc.getValue(it) }
        val m = sc.getValue(b[0]) - sc.getValue(b[1])
        val r = BigDecimal(m).setScale(4, RoundingMode.HALF_EVEN).toDouble()
        val ok = m >= minMargin * maxOf(1, text.codePointCount(0, text.length))
        return NanoResult(if (ok) b[0] else null, r, if (ok) null else "below_margin")
    }
}
