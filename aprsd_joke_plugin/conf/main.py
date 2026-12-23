from oslo_config import cfg


plugin_group = cfg.OptGroup(
    name="aprsd_joke_plugin",
    title="APRSD Slack Plugin settings",
)

plugin_opts = [
    cfg.BoolOpt(
        "enabled",
        default=False,
        help="Enable the plugin?",
    ),
    cfg.StrOpt(
        "stats_db_path",
        default="~/.aprsd/joke_stats.sqlite3",
        help="SQLite file for sent joke stats; empty string disables recording.",
    ),
]

ALL_OPTS = plugin_opts


def register_opts(cfg):
    cfg.register_group(plugin_group)
    cfg.register_opts(ALL_OPTS, group=plugin_group)


def list_opts():
    return {
        plugin_group.name: plugin_opts,
    }
