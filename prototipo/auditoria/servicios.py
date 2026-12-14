from .models import RegistroAuditoria


def registrar(usuario, accion, objeto, detalle=""):
    """Guarda un registro de auditoría. `usuario` puede ser None (tareas automáticas)."""
    if usuario is not None and not getattr(usuario, "is_authenticated", False):
        usuario = None
    return RegistroAuditoria.objects.create(
        usuario=usuario,
        accion=accion,
        entidad=objeto.__class__.__name__,
        entidad_id=str(getattr(objeto, "pk", "") or ""),
        detalle=str(detalle)[:255],
    )
