#!/usr/bin/env python3
"""Stage 2: app integration (debug-only asset install of the DEV bundle, Nano.05 probe field in the Nano panel). Idempotent. Usage: apply_patch2.py <android_repo>"""
import os, shutil, sys
repo, here = sys.argv[1], os.path.dirname(os.path.abspath(__file__))
M = os.path.join(repo, "app/src/main/java/eu/future24/nyxanative")
def sub(path, old, new, marker):
    s = open(path, encoding="utf-8").read()
    if marker in s: return
    assert old in s, (path, old[:40]); open(path, "w", encoding="utf-8").write(s.replace(old, new, 1))
# 1. debug-only asset: the DEV bundle ships only in debug builds (src/debug), never in release
ad = os.path.join(repo, "app/src/debug/assets/nano"); os.makedirs(ad, exist_ok=True)
shutil.copy(os.path.join(here, "res", "bundle.bin"), os.path.join(ad, "nano.05.language.bin"))
# 2. NanoSlots: installDevAssets + describe()
sub(os.path.join(M, "core/Build001.kt"), "    /** Runs the verified Nano.05 bundle;", '''    /** Debug builds only: copy the DEV bundle from assets into app-private storage if the slot is empty. Never overwrites, never in release. */
    fun installDevAssets(ctx: android.content.Context?, dir: File?) {
        if (ctx == null || dir == null || !eu.future24.nyxanative.BuildConfig.DEBUG) return
        val target = File(dir, "$LANGUAGE_ID.bin"); if (target.isFile && target.length() > 0) return
        try { dir.mkdirs(); ctx.assets.open("nano/$LANGUAGE_ID.bin").use { i -> target.outputStream().use { o -> i.copyTo(o) } } } catch (_: Exception) { }
    }
    /** Human-readable probe line; always labelled DEV, never a qualification claim. */
    fun describe(r: NanoResult?): String = when {
        r == null -> "slot not bound (no verified bundle)"
        r.lang == null -> "abstain (${r.abstainReason})"
        else -> "${r.lang} (margin ${r.margin}) - DEV artefact, not qualified"
    }
    /** Runs the verified Nano.05 bundle;''', "fun installDevAssets")
# 3. Host: expose dir, install before register
hp = os.path.join(M, "core/Host.kt")
sub(hp, "    init { NanoSlots.register(capabilities, context?.filesDir?.let { File(it, \"nano\") }) }",
    "    val nanoDir: File? = context?.filesDir?.let { File(it, \"nano\") }\n    init { NanoSlots.installDevAssets(context, nanoDir); NanoSlots.register(capabilities, nanoDir) }", "val nanoDir")
# 4. UI probe in the nano panel
cp = os.path.join(M, "feature/CommandFeature.kt")
sub(cp, '''                        Text(cap.id, style = NyxaType.small, color = p.text, modifier = Modifier.weight(1f)); TruthBadge(capabilityTruth(cap.state))
                    }
                }
''', '''                        Text(cap.id, style = NyxaType.small, color = p.text, modifier = Modifier.weight(1f)); TruthBadge(capabilityTruth(cap.state))
                    }
                }
                Nano05Probe(host)
''', "Nano05Probe(host)")
s = open(cp, encoding="utf-8").read()
if "private fun Nano05Probe" not in s:
    s += '''

/** Probe of the Nano.05 language slot: runs the verified on-device bundle; offline, no network. */
@Composable private fun Nano05Probe(host: AppHost) {
    val p = LocalPalette.current
    val bound = host.capabilities["nano.05.language"]?.detail?.startsWith("DEV artefact bound") == true
    if (!bound) return
    var text by remember { mutableStateOf("") }
    var out by remember { mutableStateOf<String?>(null) }
    Column(Modifier.testTag("command.nano05")) {
        OutlinedTextField(text, { text = it; out = null }, Modifier.fillMaxWidth().testTag("nano05.input"), label = { Text(t("Nano.05 Sprache testen", "Test Nano.05 language")) })
        Button({ out = NanoSlots.describe(NanoSlots.language(host.nanoDir, text)) }, Modifier.testTag("nano05.run")) { Text(t("Erkennen", "Detect")) }
        out?.let { Text(it, style = NyxaType.small, color = p.text, modifier = Modifier.testTag("nano05.out")) }
    }
}
'''
    open(cp, "w", encoding="utf-8").write(s)
print("stage2 patched", repo)
