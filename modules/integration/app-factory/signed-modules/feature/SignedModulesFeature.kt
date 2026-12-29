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

    @Composable override fun Content(host: AppHost) {
        val p = LocalPalette.current; val lang = LocalPresentation.current.language
        var generation by remember { mutableIntStateOf(0) }; var message by remember { mutableStateOf("") }
        fun act(what: String, block: () -> String) {
            message = try { block() } catch (e: ModuleRefused) { tr(lang, "Abgelehnt: ", "Refused: ") + e.code }
            host.events.record(EventKind.MODULE, "$what -> $message"); generation++
        }
        val entries = remember(generation) { host.signedModules.ids().map { id -> id to try { host.signedModules.openForUse(id) } catch (e: ModuleRefused) { null } catch (e: java.io.IOException) { null } } }
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp).testTag("page.signed"), verticalArrangement = Arrangement.spacedBy(14.dp)) {
            PageTitle(t("Erweiterungen", "Extensions"), t("Signierte Module", "Signed modules"),
                t("Module sind geprüfte Beschreibungen, kein nachgeladener Code. Sie laufen auch ohne Netz.", "Modules are verified descriptions, not downloaded code. They also work offline."))
            if (message.isNotEmpty()) Text(message, style = NyxaType.small, color = p.text, modifier = Modifier.testTag("signed.message"))
            host.files.files.filter { it.name.endsWith(".nyxamodule") }.forEach { f ->
                OutlinedButton({ act("install ${f.name}") { if (f.bytes > ModuleEnvelope.MAX_BYTES) throw ModuleRefused("size"); host.signedModules.install(f.file.readBytes()).let { "${it.id} v${it.version}" } } },
                    Modifier.fillMaxWidth().testTag("signed.install.${f.name}")) { Text(t("Prüfen und installieren: ", "Verify and install: ") + f.name) }
            }
            entries.forEach { (id, e) ->
                if (e == null) Panel { Text("$id: " + t("keine gültige Version", "no valid version"), color = p.bad, style = NyxaType.body) }
                else key(id, e.spec.version, generation) {
                    ModulePanel(host, e.spec, lang)
                    LaunchedEffect(Unit) { if (e.onTrial) host.signedModules.confirm(id, e.spec.version) }   // runs after the module was composed once
                    if (e.canRollBack) TextButton({ act("rollback $id") { host.signedModules.rollback(id).let { "${it.id} v${it.version}" } } }, Modifier.testTag("signed.rollback.$id")) { Text(t("Zurück zur vorigen Version", "Back to the previous version")) }
                }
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
                is Block.Note -> {
                    var v by remember { mutableStateOf(host.signedModules.note(m.id, b.key)) }
                    OutlinedTextField(v, { n -> try { host.signedModules.setNote(m.id, b.key, n); v = n } catch (e: Exception) { host.events.record(EventKind.ERROR, "note not saved: ${e.javaClass.simpleName}") } },
                        label = { Text(b.label.pick(lang)) }, modifier = Modifier.fillMaxWidth().testTag("signed.note.${b.key}"))
                }
            }
        }
    }
}
