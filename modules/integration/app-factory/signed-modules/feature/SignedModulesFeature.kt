package eu.future24.nyxanative.feature

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp
import eu.future24.nyxanative.core.*
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/** One page for all signed modules. Packages come from the private file store (picker or Android share), so it works offline. */
class SignedModulesFeature : FeatureModule {
    override val id = "module.signed"
    override val version = "0.1.0"
    override val flag = "module.signed"
    override val workspace = Workspace.LAB
    override val order = 80
    override val glyph = "◇"
    override fun title(language: String) = tr(language, "Module", "Modules")
    override fun onRegister(host: AppHost) {
        host.capabilities.register(Capability("plugin.signed-modules", CapabilityKind.PLUGIN, version, CapabilityState.AVAILABLE, id, "signed descriptions only, no code; trusted keys=${ModuleKeys.trusted.size}"))
    }
    override fun onUnregister(host: AppHost) = host.capabilities.update("plugin.signed-modules", CapabilityState.UNAVAILABLE, "module disabled")

    /** Loaded state of the one opened module. File and signature work runs on Dispatchers.IO, never during composition. */
    private data class Opened(val id: String, val entry: ModuleStore.Entry?, val code: String?)

    @Composable override fun Content(host: AppHost) {
        val p = LocalPalette.current; val lang = LocalPresentation.current.language; val store = host.signedModules; val scope = rememberCoroutineScope()
        var generation by remember { mutableIntStateOf(0) }; var message by remember { mutableStateOf("") }; var busy by remember { mutableStateOf(false) }
        var titles by remember { mutableStateOf<List<Pair<String, String>>>(emptyList()) }; var selected by remember { mutableStateOf<String?>(null) }; var opened by remember { mutableStateOf<Opened?>(null) }
        fun act(what: String, block: () -> ModuleSpec) {
            if (busy) return
            busy = true
            scope.launch {
                val (spec, code) = withContext(Dispatchers.IO) { try { block() to "" } catch (e: ModuleRefused) { null to e.code } catch (e: java.io.IOException) { null to "storage" } }
                message = spec?.let { "${it.id} v${it.version}" } ?: (tr(lang, "Abgelehnt: ", "Refused: ") + code)
                if (spec != null) selected = spec.id
                host.events.record(EventKind.MODULE, "$what -> $message"); generation++; busy = false
            }
        }
        LaunchedEffect(generation) { titles = withContext(Dispatchers.IO) { store.ids().map { id -> id to try { store.peek(id)?.title?.pick(lang) ?: "$id · –" } catch (e: ModuleRefused) { "$id · ${e.code}" } } } }
        // Exactly one module is opened, so a start that fails is charged to that module only.
        LaunchedEffect(selected, generation) { opened = selected?.let { id -> withContext(Dispatchers.IO) { try { Opened(id, store.openForUse(id), null) } catch (e: ModuleRefused) { Opened(id, null, e.code) } } } }
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp).testTag("page.signed"), verticalArrangement = Arrangement.spacedBy(14.dp)) {
            PageTitle(t("Erweiterungen", "Extensions"), t("Signierte Module", "Signed modules"),
                t("Module sind geprüfte Beschreibungen, kein nachgeladener Code. Sie laufen auch ohne Netz.", "Modules are verified descriptions, not downloaded code. They also work offline."))
            if (message.isNotEmpty()) Text(message, style = NyxaType.small, color = p.text, modifier = Modifier.testTag("signed.message"))
            opened?.let { o ->
                val e = o.entry
                if (e == null) Panel { Text("${o.id}: " + (o.code ?: t("keine lauffähige Version, bitte erneut installieren", "no working version, please install again")), color = p.bad, style = NyxaType.body) }
                else key(o) {
                    ModulePanel(host, e.spec, lang)
                    LaunchedEffect(Unit) { withFrameNanos { }; if (e.onTrial) withContext(Dispatchers.IO) { try { store.confirm(o.id, e.spec.version) } catch (_: ModuleRefused) { } } }   // after the first frame
                    if (e.canRollBack) TextButton({ act("rollback ${o.id}") { store.rollback(o.id) } }, Modifier.testTag("signed.rollback.${o.id}")) { Text(t("Zurück zur vorigen Version", "Back to the previous version")) }
                }
            }
            titles.forEach { (id, title) -> FilterChip(selected == id, { selected = id }, label = { Text(title) }, modifier = Modifier.testTag("signed.open.$id")) }
            host.files.files.filter { it.name.endsWith(".nyxamodule") }.forEach { f ->
                OutlinedButton({ act("install ${f.name}") { if (f.file.length() > ModuleEnvelope.MAX_BYTES) throw ModuleRefused("size"); store.install(f.file.readBytes()) } },
                    Modifier.fillMaxWidth().testTag("signed.install.${f.name}")) { Text(t("Prüfen und installieren: ", "Verify and install: ") + f.name) }
            }
        }
    }
}

@Composable private fun ModulePanel(host: AppHost, m: ModuleSpec, lang: String) {
    val p = LocalPalette.current
    Panel(Modifier.testTag("signed.${m.id}")) {
        Eyebrow("${m.dimension.name} · v${m.version}")
        Text(m.title.pick(lang), style = NyxaType.heading, color = p.text)
        m.blocks.forEach { b ->
            when (b) {
                is Block.Heading -> Text(b.text.pick(lang), style = NyxaType.heading, color = p.text)
                is Block.Body -> Text(b.text.pick(lang), style = NyxaType.body, color = p.text)
                is Block.Status -> TruthBadge(host.capabilities[b.capability]?.let { capabilityTruth(it.state) } ?: Truth.NOT_CONFIGURED, null)
                is Block.LanguageProbe -> {
                    var input by remember { mutableStateOf("") }
                    OutlinedTextField(input, { input = it.take(500) }, label = { Text(b.label.pick(lang)) }, modifier = Modifier.fillMaxWidth().testTag("signed.language"))
                    val answer = remember(input) { if (input.isBlank()) "" else NanoSlots.describe(NanoSlots.language(host.nanoDir, input)) }
                    if (answer.isNotEmpty()) Text(answer, style = NyxaType.small, color = p.muted)
                }
                is Block.Note -> NoteField(host, m.id, b, lang)
            }
        }
    }
}

/** Saves 400 ms after the last key press and when the field goes away. A problem is shown, never swallowed. */
@Composable private fun NoteField(host: AppHost, id: String, b: Block.Note, lang: String) {
    val p = LocalPalette.current; val store = host.signedModules; val scope = rememberCoroutineScope()
    var v by remember { mutableStateOf("") }; var saved by remember { mutableStateOf<String?>(null) }; var problem by remember { mutableStateOf<String?>(null) }; var attempt by remember { mutableIntStateOf(0) }
    fun save(text: String) { try { store.setNote(id, b.key, text); saved = text; problem = null } catch (e: ModuleRefused) { problem = e.code } }
    LaunchedEffect(attempt) { withContext(Dispatchers.IO) { try { val n = store.note(id, b.key); v = n; saved = n; problem = null } catch (e: ModuleRefused) { problem = e.code } } }
    LaunchedEffect(v) { if (saved != null && v != saved) { delay(400); withContext(Dispatchers.IO) { save(v) } } }
    DisposableEffect(Unit) { onDispose { if (saved != null && v != saved) save(v) } }
    OutlinedTextField(v, { v = it.take(ModuleStore.MAX_NOTE) }, enabled = saved != null, label = { Text(b.label.pick(lang)) }, modifier = Modifier.fillMaxWidth().testTag("signed.note.${b.key}"))
    problem?.let { code ->
        Text(tr(lang, "Notiz nicht gespeichert: ", "Note not saved: ") + code, color = p.bad, style = NyxaType.small)
        if (code == "notes_damaged") TextButton({ scope.launch { withContext(Dispatchers.IO) { try { store.setNotesAside(id) } catch (e: ModuleRefused) { problem = e.code } }; attempt++ } }) { Text(tr(lang, "Beschädigte Notizen beiseitelegen", "Set damaged notes aside")) }
    }
}
