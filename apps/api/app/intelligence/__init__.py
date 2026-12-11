"""NAIE, the NEXUS Adaptive Intelligence Engine.

Chooses which model answers each agent turn, within the organization's policy and budget.
``ProviderRouter`` still dispatches the chosen model to its adapter. Choosing a model never
grants a tool or a permission: those stay with ``app.tools.policy`` and the approval gateway.
"""
