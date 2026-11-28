def classFactory(iface):
    from .patch_plugin import FieldBridgeLangPackPlugin
    return FieldBridgeLangPackPlugin(iface)
