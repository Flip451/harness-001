# Local Development

## Quick Start

1. Build tool image:

```bash
cargo make build-tools
```

2. Start compose services:

```bash
cargo make up
```

3. Run bacon job in dev app container:

```bash
cargo make run
```

4. Stop compose services:

```bash
cargo make down
```

`up/run/down/logs/ps` use the dev overlay by default.
Use `*-tools` tasks when you only want the tools container.

## Useful Commands

- List tasks: `cargo make help`
- Open tools shell: `cargo make shell`
- Show compose services: `cargo make ps`
- Start bacon watcher in dev app container: `cargo make bacon`
- Run bacon test job once in dev app container: `cargo make bacon-test`
