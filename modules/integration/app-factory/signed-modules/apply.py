import pathlib,sys
R=pathlib.Path(sys.argv[1])/'app/src/main/java/eu/future24/nyxanative'
def sub(f,o,n):
    p=R/f;t=p.read_text();assert t.count(o)==1,(f,o,t.count(o));p.write_text(t.replace(o,n))
sub('App.kt','ProbeModule(), FutureContractModule()','SignedModulesFeature(), ProbeModule(), FutureContractModule()')
sub('core/Host.kt','    val models: ModelAdapterRegistry,\n) {','    val models: ModelAdapterRegistry,\n    val signedModules: ModuleStore = ModuleStore(context?.filesDir?.let { File(it, "modules") }),\n) {')
sub('core/Platform.kt','        FlagSpec("module.probe"','        FlagSpec("module.signed", false, "Signierte Module (Entwurf)", "Signed modules (draft)"),\n        FlagSpec("module.probe"')
