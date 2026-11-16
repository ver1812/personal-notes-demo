from django.core.management.base import BaseCommand

from accounts.cleanup import cleanup_expired


class Command(BaseCommand):
    help = "Remove one bounded batch of expired accounts, sessions and throttle records."

    def handle(self, **options):
        cleanup_expired()
        self.stdout.write("Expired-record cleanup batch completed.")
