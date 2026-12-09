def classFactory(iface):
    from .plugin import FigureComposerPlugin
    return FigureComposerPlugin(iface)
