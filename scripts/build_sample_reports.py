"""Generate the public landing page examples offline with the CLI PDF renderer.

Run with PYTHONPATH=src in the project environment with PyMuPDF installed
for the page previews. Site builds use the checked-in files.
"""

from pathlib import Path

from adapters.report_exporter import export_person_pdf
from core.domain.language import Language
from core.domain.models import AnalysisReport, PersonEntity, SocialProfile


def build_sample(language: Language) -> PersonEntity:
    spanish = language == Language.SPANISH
    handle = "luz_demo" if spanish else "north_demo"
    name = "Luz Prado · Ejemplo" if spanish else "Noah Vale · Sample"
    email = f"{handle}@example.invalid"
    summary = (
        "Caso ficticio. Dos cuentas usan el mismo alias, pero solo una está vinculada al proyecto de cartografía."
        "\n\n## 1. Identidad\nLa cuenta de referencia publica mapas de senderos. El otro perfil solo comparte "
        "el alias. Su titularidad sigue sin confirmarse."
        "\n\n## 4. Proyecto\nEl historial muestra dos cambios en la leyenda del mapa. "
        "Los cambios documentan la actividad del proyecto, no el domicilio de quien los publicó."
        if spanish else
        "Fictional case. Two project profiles publish the same contact address. A third uses the same handle."
        "\n\n## 1. Identity\nThe reference profile and its mirror both list north_demo@example.invalid. "
        "The address could belong to a team. The third profile has no independent link to either account."
        "\n\n## 4. Project history\nThe release notes describe a tide calendar. The public changes support "
        "a link between the projects, but cannot establish who wrote each change."
    )
    messages = (["Actualiza los símbolos del mapa", "Añade la escala a la leyenda"] if spanish else
                ["Add tide calendar to the field guide", "Correct the timezone in the tide table"])
    profiles = []
    for network in ["github", "gitlab", "reddit", "medium", "devto"]:
        observed = network in (["github", "reddit"] if spanish else ["github", "gitlab", "reddit"])
        metadata = {"scan_status": "found" if observed else "unverified"}
        if observed and network != "reddit":
            metadata.update(name=name, email=email, identity_status="anchored" if network == "github" else "corroborated")
        if network == "github":
            metadata["recent_commits"] = [{"message": message} for message in messages]
        profiles.append(SocialProfile(network_name=network, username=handle, exists=observed,
                                      url=f"https://{network}.example.invalid/{handle}", metadata=metadata))
    return PersonEntity(target=handle, profiles=profiles,
                        analysis=AnalysisReport(summary=summary, confidence=None, model="fictional-demo"))


if __name__ == "__main__":
    import pymupdf
    from PIL import Image

    destination = Path(__file__).resolve().parents[1] / "docs/assets/samples"
    destination.mkdir(parents=True, exist_ok=True)
    for language in (Language.ENGLISH, Language.SPANISH):
        person = build_sample(language)
        output = destination / f"{person.target}.pdf"
        export_person_pdf(person=person, output_path=output, language=language)
        with pymupdf.open(output) as report:
            assert len(report) == 9, "Review page selection and landing page copy"
            for number in range(1, len(report) + 1):
                pix = report[number - 1].get_pixmap(matrix=pymupdf.Matrix(1.3, 1.3))
                preview = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                preview.save(destination / f"{person.target}-{number}.webp", quality=90)
