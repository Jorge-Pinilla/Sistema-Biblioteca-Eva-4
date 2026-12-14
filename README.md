# Sistema de Gestión de Biblioteca

Proyecto de **Ingeniería de Software** (sección AP-N4-C2), hecho para la Biblioteca Municipal del Conocimiento.

**Equipo:** Mario Sanzana Lara · Jorge Pinilla Muñoz · Diego Aros Huench · Matías Vásquez Freire

Este repositorio reúne todas las entregas del proyecto. La **Evaluación 4** agrega el prototipo funcional en Django y el documento de arquitectura.

## Contenido

| Carpeta | Entrega | Descripción |
|---|---|---|
| [`docs/01_requerimientos`](docs/01_requerimientos) | Eva 1 | Especificación de Requerimientos de Software v1.1.0 |
| [`docs/02_informe_tecnico`](docs/02_informe_tecnico) | Eva 2 | Informe técnico de planificación y diseño |
| [`docs/03_diagramas_uml`](docs/03_diagramas_uml) | Eva 2 | Diagramas de casos de uso, de clases y arquitectura inicial |
| [`docs/04_casos_prueba`](docs/04_casos_prueba) | Eva 2 y 4 | Planillas de casos de prueba y proyecto `unittest` de la Eva 2 |
| [`docs/05_arquitectura`](docs/05_arquitectura) | **Eva 4** | [Documento de Arquitectura](docs/05_arquitectura/Documento_Arquitectura.md) (también en .docx) y diagramas |
| [`docs/06_evidencias`](docs/06_evidencias) | **Eva 4** | Capturas y video del prototipo |
| [`prototipo`](prototipo) | **Eva 4** | Prototipo funcional en Django con 79 pruebas automatizadas |

## Ejecutar el prototipo

Se necesita Python 3.12 o superior.

```bash
cd prototipo
./iniciar.sh          # Linux / macOS
iniciar.bat           # Windows
```

El script crea el entorno virtual, instala Django, crea la base de datos, carga datos de demostración y abre el servidor en <http://127.0.0.1:8000>. El paso a paso manual está en [`prototipo/README.md`](prototipo/README.md).

| Rol | Usuario | Contraseña (solo demo) |
|---|---|---|
| Administrador | `admin` | `Biblioteca.2026` |
| Bibliotecario | `bibliotecario` | `Biblioteca.2026` |
| Socio | `juan.perez@correo.cl` | `Biblioteca.2026` |

## Ejecutar las pruebas

```bash
cd prototipo
python manage.py test -v 2
```

## Arquitectura en una imagen

![Arquitectura](docs/05_arquitectura/diagrama_arquitectura.png)
