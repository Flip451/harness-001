# Local Development

## Quick Start

1. Build tool image:

```bash
cargo make build-tools
```

Optional (pre-build app image only):

```bash
cargo make build-dev
```

2. Start compose services:

```bash
cargo make up
```

3. Watch app logs:

```bash
cargo make logs
```

4. Stop compose services:

```bash
cargo make down
```

`up/down/logs/ps` use the dev overlay by default.
`tools` is intended to be ephemeral and is used via `docker compose run --rm ...` wrapper tasks (`fmt`, `clippy`, `test`, `ci`, etc.).

## Useful Commands

- List tasks: `cargo make help`
- Open tools shell: `cargo make shell`
- Show compose services: `cargo make ps`
- Start bacon watcher in dev app container: `cargo make bacon`
- Run bacon test job once in dev app container: `cargo make bacon-test`
- Run takt full-cycle directly: `cargo make takt-full-cycle "task summary"`
- Queue a takt task interactively: `cargo make takt-add "task summary"` then `cargo make takt-run`

## Troubleshooting

### `cargo make build-tools` fails

```text
Error: failed to solve: ...
```

- Docker BuildKit が有効か確認: `export DOCKER_BUILDKIT=1`
- Docker デーモンが起動しているか確認: `docker info`
- ディスク容量を確認: `docker system df`、不要イメージを削除: `docker system prune`

### `cargo make up` / `cargo make logs` でコンテナが起動しない

```text
Error response from daemon: ...
```

- ログを確認: `cargo make logs`
- コンテナを再作成: `cargo make down && cargo make build-tools && cargo make up`
- ボリュームをリセット（キャッシュ削除）: `docker compose down -v`

### sccache が効かない / ビルドが遅い

- sccache ボリュームが存在するか確認: `docker volume ls | grep sccache`
- ボリューム削除で初期化: `docker volume rm <project>_sccache`

#### 複数プロジェクト間でキャッシュを共有する（オプション）

デフォルトでは sccache データは名前付きボリューム（`sccache_cache`）に保存されるため、
プロジェクトごとにキャッシュが別れる。`SCCACHE_HOST_DIR` を指定するとホストディレクトリを
マウントし、複数プロジェクト・複数コンテナ間でキャッシュを再利用できる。

```bash
# ~/.bashrc / ~/.zshrc などに追記して恒久設定にすることを推奨
export SCCACHE_HOST_DIR="$HOME/.cache/sccache"

# ディレクトリを作成してから compose を起動する
mkdir -p "$SCCACHE_HOST_DIR"
cargo make build-tools
```

設定後は `docker compose down -v` でボリュームを削除してもキャッシュが失われない。

### `cargo make ci` でテストが通らない

1. ローカルでテストを確認: `cargo make test`
2. clippy エラーを確認: `cargo make clippy`
3. フォーマットを確認: `cargo make fmt-check`
4. 依存関係を確認: `cargo make deny`
5. レイヤー違反を確認: `cargo make check-layers`

### Permission denied (scripts/)

```bash
chmod +x scripts/check_layers.sh scripts/verify_architecture_docs.sh
```
