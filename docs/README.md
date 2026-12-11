# NEXUS AI documentation

```mermaid
flowchart TB
    start([Start here]) --> overview["Architecture overview"]
    overview --> flows["Request and agent flows"]
    overview --> data["Data model"]
    overview --> api["API reference"]
    overview --> sec["Security"]
    setup["Development setup"] --> ops["Backup and restore"]
    roadmap["Roadmap"]
```

| Document                                                     | Read it to...                                                         |
| ------------------------------------------------------------ | --------------------------------------------------------------------- |
| [Demo guide](DEMO.md)                                        | Run a 10-minute demo, with prompts and expected results               |
| [Architecture overview](architecture/overview.md)            | Understand the components, tenant isolation, AI layer and worker      |
| [Request and agent flows](architecture/flows.md)             | Follow sign-in, tasks, approvals, workflows, OAuth and imports        |
| [Data model](architecture/data-model.md)                     | See every table and how they relate                                   |
| [Adaptive model routing](architecture/naie.md)               | See how a model is chosen for each agent run                          |
| [Adaptive model routing status](architecture/naie-status.md) | See what is tested, and its limitations                               |
| [Roadmap](architecture/roadmap.md)                           | See what is done and what is planned                                  |
| [API reference](api/README.md)                               | Call an endpoint: method, path, role, result                          |
| [Security](security/README.md)                               | Check a control and the test that proves it                           |
| [Development setup](development/setup.md)                    | Install, configure, run and test locally                              |
| [Deploy and roll back routing](operations/naie.md)           | Turn adaptive routing on or off safely                                |
| [Backup and restore](operations/backup-and-restore.md)       | Back up, restore and run a restore drill                              |
| [Database](../database/README.md)                            | Conventions, roles and the migration list                             |
| [Project checklist](../CHECKLIST.md)                         | See what was checked, what is done and what is left before production |
