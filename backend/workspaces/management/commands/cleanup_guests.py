from django.core.management.base import BaseCommand
from django.utils import timezone

from workspaces.models import Workspace


class Command(BaseCommand):
    help = "Delete expired temporary workspaces using the local maintenance role."

    def handle(self, **options):
        _, counts = Workspace.objects.filter(
            guestsession__expires_at__lte=timezone.now()
        ).delete()
        self.stdout.write(f"Removed {counts.get(Workspace._meta.label, 0)} workspaces")
