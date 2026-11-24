from notes.content import validate_content
from notes.models import Folder, Note

SAMPLE_FOLDERS = (
    (
        "Weekend plans",
        (
            ("Coastal walk", "Pack a picnic and look for seabirds along the cliffs."),
            ("Market list", "Pick up apples, fresh bread and a bunch of mint."),
        ),
    ),
    (
        "Ideas",
        (("A window garden", "Try growing basil, chives and thyme on the kitchen windowsill."),),
    ),
)


def seed_workspace(user):
    for name, notes in SAMPLE_FOLDERS:
        folder = Folder.objects.create(owner=user, name=name)
        for title, text in notes:
            content, plain_text = validate_content(
                {
                    "type": "doc",
                    "content": [{"type": "paragraph", "content": [{"type": "text", "text": text}]}],
                }
            )
            Note.objects.create(
                owner=user, folder=folder, title=title, content=content, plain_text=plain_text
            )
