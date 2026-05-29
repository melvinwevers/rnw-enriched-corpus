"""
Prompts and few-shot examples for music extraction from Radio Nederland broadcast logs.

This package contains structured prompts for three document types:
- muziekprogramma: Dedicated music programme sections
- dagrapport: Daily broadcast reports with inline music
- centraal_draaiboek: Broadcast rundown scripts
"""

from . import centraal_draaiboek, dagrapport, muziekprogramma

__all__ = ["muziekprogramma", "dagrapport", "centraal_draaiboek"]
