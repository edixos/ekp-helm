"""Tests for how bump_dependencies.py refreshes a dependency's block in values.yaml.

Run with: pytest scripts/
Upstream default values are given inline, so the tests need neither helm nor the network.
"""
import os
import sys
import textwrap

import pytest
from ruamel.yaml import YAML

sys.path.insert(0, os.path.dirname(__file__))
from bump_dependencies import HelmChartUpdater  # noqa: E402


def dedent(text):
    return textwrap.dedent(text).lstrip("\n")


def bump(tmp_path, values, previous, new, alias="app", from_version="1.0.0", to_version="2.0.0"):
    """Run the values refresh for one dependency moving from `previous` to `new` upstream defaults."""
    chart = tmp_path / "chart"
    chart.mkdir()
    (chart / "values.yaml").write_text(dedent(values))
    upstream = {from_version: dedent(previous) if previous is not None else None, to_version: dedent(new)}
    updater = HelmChartUpdater(dry_run=True)

    def fake_upstream_values(dep):
        text = upstream.get(dep["version"])
        if text is None:
            return ""
        # the same shape _get_upstream_values returns: indented two spaces, no final newline
        return "\n".join(f"  {line}" if line.strip() else "" for line in text.rstrip("\n").split("\n"))

    updater._get_upstream_values = fake_upstream_values
    dep = {"name": "app", "alias": alias, "version": to_version, "from_version": from_version,
           "repo_url": "https://example.invalid", "repo_name": "example", "is_oci": False}
    updater._update_dependency_values(str(chart), [dep])
    text = (chart / "values.yaml").read_text()
    return text, YAML(typ="safe").load(text), updater.values_report


def test_override_inside_a_section_keeps_upstream_changes_around_it(tmp_path):
    text, data, report = bump(tmp_path, """
        app:
          agent:
            image:
              tag: v1.0.0
            # -- Enabled by default here: events need it.
            enableCred: true
            privileged: true
        """, previous="""
        agent:
          image:
            tag: v1.0.0
          enableCred: false
          privileged: true
        """, new="""
        agent:
          image:
            tag: v2.0.0
          enableCred: false
          privileged: false
          newSetting: 1
        """)
    assert data["app"]["agent"] == {"image": {"tag": "v2.0.0"}, "enableCred": True,
                                    "privileged": False, "newSetting": 1}
    assert "    # -- Enabled by default here: events need it.\n    enableCred: true\n" in text
    assert report[0]["kept"] == ["app.agent.enableCred"]


def test_untouched_values_follow_upstream_entirely(tmp_path):
    _, data, report = bump(tmp_path, """
        app:
          a: 1
          b:
            c: 2
        """, previous="""
        a: 1
        b:
          c: 2
        """, new="""
        a: 10
        b:
          c: 20
          d: 30
        """)
    assert data["app"] == {"a": 10, "b": {"c": 20, "d": 30}}
    assert report[0]["kept"] == []


def test_keys_upstream_removed_are_dropped_and_overridden_ones_reported(tmp_path):
    _, data, report = bump(tmp_path, """
        app:
          job:
            randomName: false
            ttl: 300
          legacy:
            image: old
        """, previous="""
        job:
          randomName: true
          ttl: 300
        legacy:
          image: old
        """, new="""
        job:
          ttl: 600
        """)
    assert data["app"] == {"job": {"ttl": 600}}
    assert report[0]["dropped"] == ["app.job.randomName"]


def test_wrapper_additions_are_kept_at_every_level(tmp_path):
    _, data, _ = bump(tmp_path, """
        app:
          server:
            replicas: 1
            # -- wrapper-only
            httpRoute:
              enabled: true
          externalSecrets: []
        """, previous="""
        server:
          replicas: 1
        """, new="""
        server:
          replicas: 2
        """)
    assert data["app"] == {"server": {"replicas": 2, "httpRoute": {"enabled": True}}, "externalSecrets": []}


def test_empty_alias_block_is_left_alone(tmp_path):
    text, _, _ = bump(tmp_path, "app: {}\nother: 1\n", previous="a: 1\n", new="a: 2\n")
    assert text == "app: {}\nother: 1\n"


def test_text_outside_the_block_is_unchanged(tmp_path):
    values = """
        # header comment
        app:
          a: 1

        # -- wrapper value
        httpRoutes: {}
        """
    text, _, _ = bump(tmp_path, values, previous="a: 1\n", new="a: 2\n")
    assert text == dedent(values).replace("  a: 1", "  a: 2")


def test_spacing_before_the_next_top_level_key_is_unchanged(tmp_path):
    values = """
        app:
          a: 1
          extra: kept

          b: 1

        httpRoutes: {}
        """
    text, data, _ = bump(tmp_path, values, previous="a: 1\nb: 1\n", new="a: 2\nb: 2\n")
    assert data["app"] == {"a": 2, "b": 2, "extra": "kept"}
    assert text.endswith("  extra: kept\n\nhttpRoutes: {}\n")


def test_block_scalars_lists_and_flow_mappings(tmp_path):
    _, data, report = bump(tmp_path, """
        app:
          config:
            script: |
              echo wrapper
                indented: line
            args:
            - --wrapper
            labels: {team: platform}
            keep: same
        """, previous="""
        config:
          script: |
            echo upstream
          args:
          - --upstream
          labels: {}
          keep: same
        """, new="""
        config:
          script: |
            echo upstream v2
          args:
          - --upstream-v2
          labels: {}
          keep: changed
        """)
    assert data["app"]["config"] == {"script": "echo wrapper\n  indented: line\n", "args": ["--wrapper"],
                                     "labels": {"team": "platform"}, "keep": "changed"}
    assert sorted(report[0]["kept"]) == ["app.config.args", "app.config.labels", "app.config.script"]


def test_value_after_a_key_level_comment_stays_with_its_key(tmp_path):
    _, data, _ = bump(tmp_path, """
        app:
          security:
          # fsGroup: 2000
            runAsUser: 1000
          other: 1
        """, previous="""
        security:
          runAsUser: 0
        other: 1
        """, new="""
        security:
          runAsUser: 0
        other: 2
        """)
    assert data["app"] == {"security": {"runAsUser": 1000}, "other": 2}


def test_four_space_indentation_is_normalised(tmp_path):
    _, data, _ = bump(tmp_path, """
        app:
            agent:
                enabled: true
                tag: v1
        """, previous="""
        agent:
          enabled: false
          tag: v1
        """, new="""
        agent:
          enabled: false
          tag: v2
        """)
    assert data["app"] == {"agent": {"enabled": True, "tag": "v2"}}


def test_parent_comment_follows_upstream_unless_the_wrapper_changed_it(tmp_path):
    text, _, _ = bump(tmp_path, """
        app:
          # -- upstream says v1
          a:
            x: wrapper
          # -- ekp-helm: our note
          b:
            y: wrapper
        """, previous="""
        # -- upstream says v1
        a:
          x: 1
        # -- upstream b
        b:
          y: 1
        """, new="""
        # -- upstream says v2
        a:
          x: 1
        # -- upstream b v2
        b:
          y: 1
        """)
    assert "# -- upstream says v2\n  a:" in text
    assert "# -- ekp-helm: our note\n  b:" in text


def test_parent_comment_the_wrapper_only_lost_comes_back_from_upstream(tmp_path):
    text, _, _ = bump(tmp_path, """
        app:
          image:
            tag: pinned
        """, previous="""
        ## Use an alternate scheduler
        # schedulerName: default

        image:
          tag: v1
        """, new="""
        ## Use an alternate scheduler
        # schedulerName: default

        image:
          tag: v2
          pullPolicy: IfNotPresent
        """)
    assert "  ## Use an alternate scheduler\n  # schedulerName: default\n\n  image:\n    tag: pinned\n" in text


def test_unreadable_previous_version_falls_back_and_is_reported(tmp_path):
    _, data, report = bump(tmp_path, """
        app:
          a: 1
          extra: kept
        """, previous=None, new="""
        a: 2
        """)
    assert data["app"] == {"a": 2, "extra": "kept"}
    assert "could not be read" in report[0]["fallback"]


def test_running_the_same_bump_twice_changes_nothing(tmp_path):
    values = """
        app:
          agent:
            # -- ours
            enableCred: true
            tag: v2
          extra: 1
        """
    first, _, _ = bump(tmp_path, values, previous="agent:\n  enableCred: false\n  tag: v1\n",
                       new="agent:\n  enableCred: false\n  tag: v2\n")
    (tmp_path / "chart").rename(tmp_path / "first")
    second, _, _ = bump(tmp_path, first, previous="agent:\n  enableCred: false\n  tag: v2\n",
                        new="agent:\n  enableCred: false\n  tag: v2\n", from_version="2.0.0")
    assert second == first


@pytest.mark.parametrize("extras", [True, False])
def test_pr_body_lists_dropped_overrides(extras):
    updater = HelmChartUpdater(dry_run=True)
    updater.values_report = [{"chart": "zammad", "alias": "zammad", "kept": ["zammad.a"],
                              "dropped": ["zammad.job.randomName"] if extras else []}]
    md = updater._values_report_markdown()
    assert ("`zammad.job.randomName`" in md) is extras
    assert "`zammad.a`" in md
