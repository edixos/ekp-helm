#!/usr/bin/env python3

import os
import re
import sys
import json
import shutil
import logging
import tempfile
import requests
import semver
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from ruamel.yaml import YAML

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

yaml = YAML()
yaml.preserve_quotes = True
yaml.indent(mapping=2, sequence=4, offset=2)
yaml.width = 120

class HelmChartUpdater:
    def __init__(self, dry_run=False, skip_pr=True, update_values=True, target_chart=None):
        self.dry_run = dry_run
        self.skip_pr = skip_pr
        self.update_values = update_values
        self.target_chart = target_chart
        self.chart_updates = []
        self.repo_cache = {}
        self.version_cache = {}
        self.values_report = []
        self.branch_name = f"chore/bump-helm-deps-{datetime.now().strftime('%Y-%m-%d')}"
        logger.info(f"Running with: dry_run={dry_run}, skip_pr={skip_pr}, update_values={update_values}, target_chart={target_chart}")
    
    def is_oci_repo(self, repo_url):
        """Check if a repository URL is OCI-based."""
        return repo_url.startswith('oci://')

    @staticmethod
    def is_vendored(dep):
        """A dependency with no repository is vendored in the chart's charts/ folder and bumped by hand."""
        return not (dep.get('repository') or '').strip()
        
    def run_command(self, cmd, cwd=None):
        try:
            result = subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, text=True, shell=isinstance(cmd, str))
            return result.stdout.strip()
        except subprocess.CalledProcessError as e:
            logger.error(f"Command failed: {cmd}\nError: {e.stderr}")
            return None
    
    # STEP 1: Add Helm repository and cache it
    def add_helm_repo(self, repo_url):
        """Add HTTP Helm repository. Not applicable for OCI."""
        if self.is_oci_repo(repo_url):
            return None
            
        if repo_url in self.repo_cache:
            return self.repo_cache[repo_url]
        
        clean_url = repo_url.replace('https://', '').replace('http://', '').rstrip('/')
        repo_name = re.sub(r'[^a-z0-9]+', '-', clean_url.lower()).strip('-')
        
        logger.info(f"Adding Helm repo {repo_name}: {repo_url}")
        if self.run_command(['helm', 'repo', 'add', repo_name, repo_url, '--force-update']):
            self.repo_cache[repo_url] = repo_name
            return repo_name
        return None

    def update_all_repos(self):
        """Run a single 'helm repo update' after all repos have been added."""
        if self.repo_cache:
            logger.info("Running helm repo update for all repositories")
            self.run_command(['helm', 'repo', 'update'])

    def _prefetch_latest_versions(self, charts_dir):
        """Fetch latest versions for all dependencies in parallel using threads."""
        tasks = []
        for chart_name in sorted(os.listdir(charts_dir)):
            if self.target_chart and chart_name != self.target_chart:
                continue
            chart_path = os.path.join(charts_dir, chart_name)
            chart_yaml_path = os.path.join(chart_path, 'Chart.yaml')
            if not os.path.isdir(chart_path) or not os.path.exists(chart_yaml_path):
                continue
            with open(chart_yaml_path) as f:
                chart_data = yaml.load(f)
            for dep in chart_data.get('dependencies', []):
                if self.is_vendored(dep):
                    continue
                repo_url = dep['repository']
                dep_name = dep['name']
                repo_name = self.repo_cache.get(repo_url)
                cache_key = (repo_url, dep_name)
                if cache_key not in self.version_cache:
                    tasks.append((repo_url, dep_name, repo_name, cache_key))

        if not tasks:
            return

        logger.info(f"Prefetching latest versions for {len(tasks)} dependencies in parallel")
        with ThreadPoolExecutor(max_workers=8) as executor:
            futures = {
                executor.submit(self.get_latest_version, repo_url, dep_name, repo_name): cache_key
                for repo_url, dep_name, repo_name, cache_key in tasks
            }
            for future in as_completed(futures):
                cache_key = futures[future]
                try:
                    version = future.result()
                    self.version_cache[cache_key] = version
                except Exception as e:
                    logger.warning(f"Failed to prefetch version for {cache_key}: {e}")
                    self.version_cache[cache_key] = None
    
    # STEP 2: Get latest version of a chart
    def get_latest_version(self, repo_url, chart_name, repo_name=None):
        """Get the latest version of a chart from either HTTP or OCI repository."""
        if self.is_oci_repo(repo_url):
            oci_ref = f"{repo_url}/{chart_name}"
            
            result = self.run_command(['helm', 'show', 'chart', oci_ref])
            
            if not result:
                logger.warning(f"Could not fetch chart info from OCI: {oci_ref}")
                return None
            
            try:
                chart_info = yaml.load(result)
                return chart_info.get('version')
            except Exception as e:
                logger.error(f"Error parsing OCI chart info: {e}")
                return None
        else:
            if not repo_name:
                logger.error("repo_name is required for HTTP repositories")
                return None
                
            result = self.run_command(['helm', 'search', 'repo', f'{repo_name}/{chart_name}', '-o', 'json'])
            if not result: return None
            
            try:
                search_results = json.loads(result)
                return search_results[0]['version'] if search_results else None
            except (json.JSONDecodeError, IndexError, KeyError) as e:
                logger.error(f"Error parsing helm search results: {e}")
                return None
    
    # STEP 3: Main chart update processing
    def update_single_chart(self, chart_path):
        chart_yaml_path = os.path.join(chart_path, 'Chart.yaml')
        if not os.path.exists(chart_yaml_path): return False
        
        with open(chart_yaml_path) as f:
            chart_data = yaml.load(f)
        
        if 'dependencies' not in chart_data: return False
        
        chart_name = os.path.basename(chart_path)
        logger.info(f"Checking dependencies for {chart_name}")
        chart_updated, updated_deps = self._check_and_update_dependencies(chart_data, chart_name)
        
        if chart_updated and not self.dry_run:
            self._bump_chart_version(chart_data, chart_name)
            self._update_app_version(chart_data, updated_deps)
            self._save_chart_yaml(chart_data, chart_yaml_path, chart_name)
            self._update_chart_dependencies(chart_path, chart_name)
            
            if self.update_values and updated_deps:
                self._update_dependency_values(chart_path, updated_deps)
            
            if not self._run_chart_tools(chart_path, chart_name):
                logger.warning(f"Chart {chart_name} failed linting, will not be committed")
                return False
            
        return chart_updated

    # STEP 4: Check and update each dependency
    def _check_and_update_dependencies(self, chart_data, chart_name):
        chart_updated = False
        updated_deps = []
        
        for dep in chart_data['dependencies']:
            if self.is_vendored(dep):
                logger.info(f"Skipping vendored dependency {dep['name']} in {chart_name} (no repository, bump by hand)")
                continue
            name = dep['name']
            current_version = dep['version']
            repo_url = dep['repository']
            alias = dep.get('alias', name)
            
            is_oci = self.is_oci_repo(repo_url)
            repo_name = self.repo_cache.get(repo_url) if not is_oci else None
            
            # Use prefetched version from cache, fall back to live fetch
            cache_key = (repo_url, name)
            if cache_key in self.version_cache:
                latest_version = self.version_cache[cache_key]
            elif is_oci:
                logger.info(f"Processing OCI dependency: {name} from {repo_url}")
                latest_version = self.get_latest_version(repo_url, name)
            else:
                if not repo_name:
                    repo_name = self.add_helm_repo(repo_url)
                if not repo_name: continue
                latest_version = self.get_latest_version(repo_url, name, repo_name)
            
            if not latest_version:
                logger.warning(f"Could not find latest version for {name}")
                continue
            
            try:
                compare_current = current_version.lstrip('v')
                compare_latest = latest_version.lstrip('v')
                
                if semver.compare(compare_latest, compare_current) > 0:
                    logger.info(f"Update available for {name}: {current_version} → {latest_version}")
                    
                    if not self.dry_run:
                        dep['version'] = latest_version
                        chart_updated = True
                        self.chart_updates.append({
                            'chart': chart_name,
                            'dependency': name,
                            'from_version': current_version,
                            'to_version': latest_version
                        })
                        updated_deps.append({
                            'name': name,
                            'alias': alias,
                            'version': latest_version,
                            'from_version': current_version,
                            'repo_url': repo_url,
                            'repo_name': repo_name,
                            'is_oci': is_oci
                        })
                    else:
                        logger.info(f"DRY RUN: Would update {name} from {current_version} to {latest_version}")
            except ValueError as e:
                logger.warning(f"Invalid semver comparison: {current_version} vs {latest_version}: {e}")
        
        return chart_updated, updated_deps

    # STEP 5: Bump chart version
    def _bump_chart_version(self, chart_data, chart_name):
        if 'version' not in chart_data: return
            
        current_version = chart_data['version']
        version_parts = current_version.split('.')
        
        if len(version_parts) >= 3:
            try:
                patch = int(version_parts[-1])
                version_parts[-1] = str(patch + 1)
                new_version = '.'.join(version_parts)
                chart_data['version'] = new_version
                logger.info(f"Bumped chart version: {current_version} → {new_version}")
            except ValueError:
                logger.warning(f"Could not bump version for {chart_name}: non-numeric patch")

    # STEP 6: Update values.yaml with upstream defaults
    @staticmethod
    def _split_keys(block_lines, indentation):
        """Split mapping lines whose keys sit at `indentation` into {key: text lines}, the key order and
        the trailing comment lines. Each key keeps the comments directly above it."""
        key_re = re.compile(r'^ {%d}(?!-(\s|$))([^\s#][^:]*):(\s|$)' % indentation)
        segments, order, current, pending = {}, [], None, []
        for line in block_lines:
            match = key_re.match(line)
            if match:
                current = match.group(2).strip().strip('"\'')
                segments[current] = pending + [line]
                order.append(current)
                pending = []
            elif not line.strip() or line.strip().startswith('#'):
                if pending or (line.strip() and len(line) - len(line.lstrip()) == indentation):
                    pending.append(line)
                elif current is not None:
                    segments[current].append(line)
            elif current is not None:
                # A value line after comments at key level still belongs to the current key.
                segments[current].extend(pending + [line])
                pending = []
        return segments, order, pending

    @staticmethod
    def _shift(lines, from_indent, to_indent):
        """Re-indent lines so that `from_indent` becomes `to_indent`."""
        delta = to_indent - from_indent
        shifted = []
        for line in lines:
            if not line.strip():
                shifted.append(line)
            elif delta >= 0:
                shifted.append(' ' * delta + line)
            else:
                spaces = len(line) - len(line.lstrip(' '))
                shifted.append(line[min(spaces, -delta):])
        return shifted

    @staticmethod
    def _header_and_body(segment, indentation):
        """Split a key's lines into its header (comments and the key line) and its body."""
        key_re = re.compile(r'^ {%d}(?!-(\s|$))[^\s#][^:]*:' % indentation)
        i = next(i for i, line in enumerate(segment) if key_re.match(line))
        return segment[:i + 1], segment[i + 1:]

    @staticmethod
    def _child_indent(body):
        """Indentation of a block mapping's keys, or None if the body holds no key."""
        for line in body:
            if line.strip() and not line.strip().startswith('#'):
                return len(line) - len(line.lstrip())
        return None

    def _merge_mapping(self, cur_lines, cur_ind, new_lines, new_ind, prev_lines, prev_ind,
                       cur, new, prev, out_ind, path, report):
        """Merge one mapping level of values.yaml, as text so that comments survive.

        For each key upstream defines now:
        - the wrapper value equals the previous upstream default: take the new upstream value;
        - it differs and both sides are mappings: merge one level down;
        - it differs otherwise: keep the wrapper value, which is a deliberate override.
        Keys upstream never defined are wrapper additions and are kept. Keys upstream defined
        before but removed now are dropped; an override among them is reported.
        Returns None when the text and the parsed values do not line up, so that the caller
        falls back to keeping the whole wrapper segment.
        """
        cur_seg, cur_order, _ = self._split_keys(cur_lines, cur_ind)
        new_seg, new_order, new_tail = self._split_keys(new_lines, new_ind)
        prev_seg = self._split_keys(prev_lines, prev_ind)[0] if prev_lines is not None else {}
        if set(cur_order) != {str(k) for k in cur} or set(new_order) != {str(k) for k in new}:
            return None
        cur = {str(k): v for k, v in cur.items()}
        new = {str(k): v for k, v in new.items()}
        prev = {str(k): v for k, v in prev.items()}

        out = []
        for key in new_order:
            dotted = f"{path}.{key}"
            if key not in cur or cur[key] == prev.get(key):
                out.extend(self._shift(new_seg[key], new_ind, out_ind))
                continue
            merged = None
            if (isinstance(cur[key], dict) and cur[key] and isinstance(new[key], dict) and new[key]
                    and isinstance(prev.get(key, {}), dict)):
                merged = self._merge_child(key, cur_seg, cur_ind, new_seg, new_ind, prev_seg, prev_ind,
                                           cur, new, prev, out_ind, dotted, report)
            if merged is None:
                logger.info(f"Keeping {dotted} in values.yaml (overrides the upstream default)")
                report['kept'].append(dotted)
                merged = self._shift(cur_seg[key], cur_ind, out_ind)
            out.extend(merged)
        out.extend(self._shift(new_tail, new_ind, out_ind))
        for key in cur_order:
            if key in new:
                continue
            dotted = f"{path}.{key}"
            if key in prev:
                if cur[key] != prev[key]:
                    logger.warning(f"Dropping {dotted} from values.yaml: upstream removed it, the wrapper had overridden it")
                    report['dropped'].append(dotted)
                else:
                    logger.info(f"Dropping {dotted} from values.yaml (removed upstream)")
                continue
            logger.info(f"Keeping {dotted} in values.yaml (not an upstream value)")
            if out and out[-1].strip() and out_ind == 2:
                out.append('\n')
            out.extend(self._shift(cur_seg[key], cur_ind, out_ind))
        return out

    def _merge_child(self, key, cur_seg, cur_ind, new_seg, new_ind, prev_seg, prev_ind,
                     cur, new, prev, out_ind, dotted, report):
        """Merge the mapping under `key` one level down, or None if it is not block-style on both sides."""
        cur_head, cur_body = self._header_and_body(cur_seg[key], cur_ind)
        new_head, new_body = self._header_and_body(new_seg[key], new_ind)
        cur_child, new_child = self._child_indent(cur_body), self._child_indent(new_body)
        if cur_child is None or new_child is None or cur_child <= cur_ind or new_child <= new_ind:
            return None
        prev_body, prev_child, prev_head = None, None, None
        if key in prev_seg:
            prev_head, prev_body = self._header_and_body(prev_seg[key], prev_ind)
            prev_child = self._child_indent(prev_body)
            if prev_child is None:
                prev_body = None
        merged = self._merge_mapping(cur_body, cur_child, new_body, new_child, prev_body, prev_child,
                                     cur[key], new[key], prev.get(key) or {}, out_ind + 2, dotted, report)
        if merged is None:
            return None
        # Comments above the key: the wrapper's when it wrote a line of its own there, else the new
        # upstream ones (a wrapper header that only lacks upstream lines is not a deliberate change).
        strip = lambda head: [line.strip() for line in head if line.strip()]
        upstream_head = set(strip(prev_head or []))
        use_cur = any(line not in upstream_head for line in strip(cur_head))
        head, head_ind = (cur_head, cur_ind) if use_cur else (new_head, new_ind)
        return self._shift(head, head_ind, out_ind) + merged

    @staticmethod
    def _split_top_level_keys(block_lines, indentation):
        """Split an alias block into {key: text lines} (each key keeps its leading comments), the key order, and trailing comment lines."""
        key_re = re.compile(r'^ {%d}(?!-(\s|$))([^\s#][^:]*):' % indentation)
        segments, order, current, pending = {}, [], None, []
        for line in block_lines:
            match = key_re.match(line)
            if match:
                current = match.group(2).strip().strip('"\'')
                segments[current] = pending + [line]
                order.append(current)
                pending = []
            elif line.strip().startswith('#') and len(line) - len(line.lstrip()) == indentation:
                pending.append(line)
            elif current is not None:
                if pending:
                    pending.append(line)
                else:
                    segments[current].append(line)
        return segments, order, pending

    def _merge_top_level(self, block_lines, indentation, upstream_lines, current_values, previous_defaults, alias):
        """Fallback when the values cannot be compared setting by setting: whole top-level keys
        under the alias are kept when they differ from the previous upstream default."""
        current, order, _ = self._split_top_level_keys(block_lines, indentation)
        upstream, upstream_order, upstream_tail = self._split_top_level_keys(upstream_lines, 2)
        reindent = lambda seg: [f"  {line[indentation:]}" if line.strip() else line for line in seg]
        block = []
        for key in upstream_order:
            overridden = (previous_defaults is not None and key in current_values
                          and current_values[key] != previous_defaults.get(key))
            if overridden:
                logger.info(f"Keeping {alias}.{key} in values.yaml (overrides the upstream default)")
                block.extend(reindent(current[key]))
            else:
                block.extend(upstream[key])
        block.extend(upstream_tail)
        for key in order:
            if key not in upstream:
                logger.info(f"Keeping {alias}.{key} in values.yaml (not an upstream value)")
                if block and block[-1].strip():
                    block.append('\n')
                block.extend(reindent(current[key]))
        return block

    def _update_dependency_values(self, chart_path, updated_deps):
        """Refresh each dependency's block in values.yaml with the new upstream defaults.

        An explicit `<alias>: {}` is left alone: the chart chose not to mirror upstream defaults.
        Otherwise every value is compared with the previous upstream version's default, down to
        single settings (see _merge_mapping): values the wrapper changed are kept with their
        comments, everything else follows upstream, values only the wrapper defines are kept and
        values upstream removed are dropped.
        """
        values_path = os.path.join(chart_path, 'values.yaml')
        chart_name = os.path.basename(os.path.normpath(chart_path))
        if not os.path.exists(values_path):
            with open(values_path, 'w') as f:
                f.write("# Default values\n")
        try:
            with open(values_path, 'r') as f:
                lines = f.readlines()
            for dep in updated_deps:
                alias = dep['alias']
                alias_re = re.compile(r'^%s:(\s*(#.*)?)?$' % re.escape(alias))
                inline_re = re.compile(r'^%s:\s*\{\s*\}\s*(#.*)?$' % re.escape(alias))
                alias_line_index = next((i for i, line in enumerate(lines)
                                         if alias_re.match(line.rstrip()) or inline_re.match(line.rstrip())), -1)
                if alias_line_index >= 0 and inline_re.match(lines[alias_line_index].rstrip()):
                    logger.info(f"Keeping '{alias}: {{}}' in values.yaml as is (chart does not mirror upstream defaults)")
                    continue

                upstream_lines = self._upstream_block_lines(dep, dep['version'])
                if not upstream_lines:
                    continue

                if alias_line_index < 0:
                    new_content = list(lines)
                    if new_content and new_content[-1].strip():
                        new_content.append('\n')
                    new_content.append(f"{alias}:\n")
                    new_content.extend(upstream_lines)
                else:
                    indentation, end_index = None, alias_line_index + 1
                    for i in range(alias_line_index + 1, len(lines)):
                        if not lines[i].strip():
                            continue
                        if lines[i][0].isspace():
                            indentation = len(lines[i]) - len(lines[i].lstrip())
                        break
                    if indentation is not None:
                        end_index = len(lines)
                        for i in range(alias_line_index + 1, len(lines)):
                            if lines[i].strip() and not lines[i].startswith(' ' * indentation):
                                end_index = i
                                break
                        # Blank lines before the next top-level key stay outside the block.
                        while end_index > alias_line_index + 1 and not lines[end_index - 1].strip():
                            end_index -= 1

                    block = upstream_lines
                    if indentation is not None:
                        current_values = self._load_alias_values(lines, alias)
                        prev_lines = self._upstream_block_lines(dep, dep.get('from_version'))
                        previous_defaults = self._parse_block(prev_lines) if prev_lines else None
                        new_defaults = self._parse_block(upstream_lines)
                        report = {'kept': [], 'dropped': []}
                        merged = None
                        if previous_defaults is not None and new_defaults is not None:
                            merged = self._merge_mapping(lines[alias_line_index + 1:end_index], indentation,
                                                         upstream_lines, 2, prev_lines, 2,
                                                         current_values, new_defaults, previous_defaults,
                                                         2, alias, report)
                        if merged is None:
                            if previous_defaults is None:
                                reason = "the previous upstream defaults could not be read"
                            elif new_defaults is None:
                                reason = "the new upstream defaults could not be parsed"
                            else:
                                reason = "its text and parsed values do not line up"
                            logger.warning(f"Comparing {alias} setting by setting failed ({reason}); "
                                           f"falling back to whole top-level keys")
                            block = self._merge_top_level(lines[alias_line_index + 1:end_index], indentation,
                                                          upstream_lines, current_values, previous_defaults, alias)
                            self.values_report.append({'chart': chart_name, 'alias': alias, 'kept': [],
                                                       'dropped': [], 'fallback': reason})
                        else:
                            block = merged
                            self.values_report.append({'chart': chart_name, 'alias': alias, **report})
                        # The blank lines that separated the block from the next key are kept outside it.
                        while block and not block[-1].strip():
                            block.pop()
                    new_content = lines[:alias_line_index] + [f"{alias}:\n"] + block + lines[end_index:]

                with open(values_path, 'w') as f:
                    f.writelines(new_content)
                lines = new_content
                logger.info(f"Updated values for {alias}")
        except Exception as e:
            logger.error(f"Error updating values.yaml: {str(e)}")

    @staticmethod
    def _load_alias_values(lines, alias):
        """Parsed values currently under `<alias>:` in values.yaml, or {}."""
        try:
            data = YAML(typ='safe').load(''.join(lines)) or {}
            block = data.get(alias)
            return block if isinstance(block, dict) else {}
        except Exception as e:
            logger.warning(f"Could not parse values.yaml to find overrides of {alias}: {e}")
            return {}

    def _upstream_block_lines(self, dep, version):
        """Upstream default values of a dependency at a version, as lines indented under the alias."""
        if not version:
            return None
        text = self._get_upstream_values({**dep, 'version': version})
        if not text:
            return None
        text = "\n".join(line for line in text.splitlines() if line.strip() not in ("---", "..."))
        return [f"{line}\n" for line in text.split('\n')]

    @staticmethod
    def _parse_block(block_lines):
        """Parse lines indented under an alias into a dict, or None."""
        try:
            data = YAML(typ='safe').load(''.join(line[2:] if line.startswith('  ') else line
                                                 for line in block_lines)) or {}
            return data if isinstance(data, dict) else None
        except Exception as e:
            logger.warning(f"Could not parse upstream default values: {e}")
            return None

    def _get_upstream_values(self, dep):
        """Get upstream default values for a dependency (works for both OCI and HTTP)."""
        try:
            if dep['is_oci']:
                # For OCI repositories, we use the full OCI reference
                oci_ref = f"{dep['repo_url']}/{dep['name']}"
                output = self.run_command(['helm', 'show', 'values', oci_ref, '--version', dep['version']])
            else:
                # For HTTP repositories, we use repo_name/chart_name
                output = self.run_command(['helm', 'show', 'values', f"{dep['repo_name']}/{dep['name']}", '--version', dep['version']])
            
            if not output:
                return ""
            
            lines = output.split('\n')
            formatted_lines = []
            start_idx = 1 if lines and not lines[0].strip() else 0
            for i, line in enumerate(lines[start_idx:], start=start_idx):
                if line.strip():
                    formatted_lines.append(f"  {line}")
                else:
                    formatted_lines.append("")
            return '\n'.join(formatted_lines)
        except Exception as e:
            logger.error(f"Error formatting upstream values for {dep['name']}: {str(e)}")
            return ""

    def get_chart_app_version(self, dep):
        """Get the appVersion from a chart (works for both OCI and HTTP)."""
        try:
            if dep['is_oci']:
                # For OCI repositories
                oci_ref = f"{dep['repo_url']}/{dep['name']}"
                result = self.run_command(['helm', 'show', 'chart', oci_ref, '--version', dep['version']])
            else:
                # For HTTP repositories
                result = self.run_command(
                    ['helm', 'show', 'chart', f"{dep['repo_name']}/{dep['name']}", '--version', dep['version']]
                )
            
            if not result:
                return None

            chart_info = yaml.load(result)
            return chart_info.get('appVersion')
        except Exception as e:
            logger.error(f"Error parsing chart info for {dep['name']}: {e}")
            return None
    
    def _update_app_version(self, chart_data, updated_deps):
        """Update appVersion only if there's a direct dependency matching the chart name."""
        if not updated_deps:
            return

        # Get the parent chart name
        parent_chart_name = chart_data.get('name', '').lower()
        
        def normalize(name):
            """Normalize chart name by removing non-alphanumeric characters for fuzzy matching."""
            return re.sub(r'[^a-z0-9]', '', name.lower())

        normalized_parent = normalize(parent_chart_name)

        matching_dep = None
        for dep in updated_deps:
            dep_name = dep['name']
            dep_alias = dep['alias']
            
            # Check if dependency name or alias matches the parent chart name (fuzzy)
            if normalize(dep_name) == normalized_parent or normalize(dep_alias) == normalized_parent:
                matching_dep = dep
                logger.info(f"Found matching dependency for appVersion update: {dep_name} (alias: {dep_alias})")
                break
        
        if not matching_dep:
            logger.info(
                f"No direct dependency matching chart name '{parent_chart_name}' found. "
                f"Skipping appVersion update (this chart likely wraps different dependencies)."
            )
            return
        
        # Update appVersion from the matching dependency
        upstream_app_version = self.get_chart_app_version(matching_dep)

        if upstream_app_version:
            old = chart_data.get("appVersion")
            chart_data["appVersion"] = upstream_app_version
            logger.info(
                f"Updated appVersion: {old} → {upstream_app_version} "
                f"(from dependency: {matching_dep['name']})"
            )
        else:
            logger.warning(
                f"No upstream appVersion found for {matching_dep['name']}, keeping existing appVersion"
            )

    def _save_chart_yaml(self, chart_data, chart_path, chart_name):
        with open(chart_path, 'w') as f:
            yaml.dump(chart_data, f)
        logger.info(f"Updated Chart.yaml for {chart_name}")
    
    def _update_chart_dependencies(self, chart_path, chart_name):
        logger.info(f"Running helm dependency update for {chart_name}")
        if self.run_command(['helm', 'dependency', 'update'], cwd=chart_path):
            logger.info(f"Successfully updated dependencies for {chart_name}")
    
    def _run_chart_tools(self, chart_path, chart_name):
        self._run_fix_lint(chart_path, chart_name)
        self._run_helm_docs(chart_path, chart_name)        
        lint_success = self._run_helm_lint(chart_path, chart_name)        
        if not lint_success:
            return False
        prom_rules_success = self._check_prometheus_rules(chart_path, chart_name)
        if not prom_rules_success:
            return False
        prom_tests_success = self._test_prometheus_rules(chart_path, chart_name)
        if not prom_tests_success:
            return False
        pluto_success = self._run_pluto_check(chart_path, chart_name)
        if not pluto_success:
            return False        
        return True

    def _run_fix_lint(self, chart_path, chart_name):
        fix_lint_script = "./scripts/fix-lint.sh"

        if not os.path.exists(fix_lint_script):
            logger.warning("fix-lint.sh script not found")
            return

        files_to_fix = ["values.yaml", "Chart.yaml"]

        for filename in files_to_fix:
            file_path = os.path.join(chart_path, filename)

            if os.path.exists(file_path):
                if self.run_command(['bash', fix_lint_script, file_path]):
                    logger.info(f"Fixed lint for {chart_name}/{filename}")
                else:
                    logger.warning(f"Failed to fix lint for {chart_name}/{filename}")
            else:
                logger.warning(f"No {filename} found for {chart_name}")

    def _run_helm_docs(self, chart_path, chart_name):
        logger.info(f"Running helm-docs for {chart_name}")        
        if self.run_command(['helm-docs'], cwd=chart_path):
            readme_path = os.path.join(chart_path, "README.md")
            if os.path.exists(readme_path):
                logger.info(f"README.md exists at {readme_path}")
            else:
                logger.warning(f"README.md was not created at {readme_path}")

    def _run_helm_lint(self, chart_path, chart_name):
        chart_dir = os.path.dirname(os.path.dirname(chart_path))
        rel_chart_path = os.path.relpath(chart_path, chart_dir)                
        global_ct_config = os.path.join(chart_dir, ".github/configs/ct.yaml")
        global_lint_config = os.path.join(chart_dir, ".github/configs/lintconf.yaml")
        local_ct_config = os.path.join(chart_path, "ct.yaml")        
        ct_cmd = ['ct', 'lint', '--charts', rel_chart_path]
        if os.path.exists(global_ct_config):
            ct_cmd.extend(['--config', os.path.relpath(global_ct_config, chart_dir)])
        elif os.path.exists(local_ct_config):
            ct_cmd.extend(['--config', os.path.relpath(local_ct_config, chart_dir)])
        if os.path.exists(global_lint_config):
            ct_cmd.extend(['--lint-conf', os.path.relpath(global_lint_config, chart_dir)])
        try:
            result = subprocess.run(ct_cmd, cwd=chart_dir, check=True, 
                                capture_output=True, text=True)
            logger.info(f"Linting completed for {chart_name}")
            return True
        except subprocess.CalledProcessError as e:
            error_message = e.stderr or e.stdout
            logger.warning(f"Linting failed for {chart_name}, skipping this chart")
            logger.warning(f"Error: {error_message}")            
            self.chart_updates = [update for update in self.chart_updates if update['chart'] != chart_name]            
            self.create_github_issue(chart_name, error_message)
            return False

    def _run_pluto_check(self, chart_path, chart_name):
        """Run Pluto to check for deprecated API versions"""
        logger.info(f"Running Pluto checks for {chart_name}")
        tmp_dir = tempfile.mkdtemp(prefix=f"pluto-{chart_name}-")
        try:
            pluto_values = os.path.join(chart_path, "tests/pluto/values.yaml")
            template_cmd = ['helm', 'template', chart_name, chart_path, '--output-dir', tmp_dir]
            if os.path.exists(pluto_values):
                template_cmd.extend(['-f', pluto_values])

            result = self.run_command(template_cmd)
            if result is None:
                logger.warning(f"Helm template rendering failed for {chart_name}, skipping this chart")
                self.chart_updates = [update for update in self.chart_updates if update['chart'] != chart_name]
                try:
                    cmd_result = subprocess.run(template_cmd, capture_output=True, text=True)
                    error_message = cmd_result.stderr or cmd_result.stdout
                except Exception:
                    error_message = "Failed to render Helm templates for Pluto check"
                self.create_github_issue(
                    chart_name,
                    f"Helm template rendering failed for Pluto check:\n\n```\n{error_message}\n```"
                )
                return False

            pluto_cmd = [
                'pluto', 'detect-files', '-d', tmp_dir,
                '--ignore-deprecations',
                '-t', 'k8s=v1.31.0,cert-manager=v1.17.0,istio=v1.24.0',
                '-o', 'wide'
            ]
            result = subprocess.run(pluto_cmd, check=True, capture_output=True, text=True)

            if "Deprecated APIs:" in result.stdout and "No deprecated resource" not in result.stdout:
                logger.warning(f"Pluto found deprecated APIs in {chart_name}")
                self.chart_updates = [update for update in self.chart_updates if update['chart'] != chart_name]
                self.create_github_issue(
                    chart_name,
                    f"Pluto detected deprecated Kubernetes APIs:\n\n```\n{result.stdout}\n```"
                )
                return False
            logger.info(f"Pluto checks passed for {chart_name}")
            return True
        except subprocess.CalledProcessError as e:
            error_message = e.stderr or e.stdout
            logger.warning(f"Pluto checks failed for {chart_name}, skipping this chart")
            logger.warning(f"Error: {error_message}")
            self.chart_updates = [update for update in self.chart_updates if update['chart'] != chart_name]
            self.create_github_issue(
                chart_name,
                f"Pluto checks failed:\n\n```\n{error_message}\n```"
            )
            return False
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    def _check_prometheus_rules(self, chart_path, chart_name):
        """Check Prometheus rules for validity using native promtool."""
        rules_dir = os.path.join(chart_path, "resources/prometheus-rules")
        if not os.path.exists(rules_dir) or not os.listdir(rules_dir):
            logger.info(f"No Prometheus rules found for {chart_name}, skipping check")
            return True
        logger.info(f"Checking Prometheus rules for {chart_name}")
        try:
            rule_files = [
                os.path.join(rules_dir, f)
                for f in os.listdir(rules_dir)
                if os.path.isfile(os.path.join(rules_dir, f))
            ]
            if not rule_files:
                return True
            result = subprocess.run(
                ['promtool', 'check', 'rules'] + rule_files,
                check=True, capture_output=True, text=True
            )
            logger.info(f"Prometheus rules check passed for {chart_name}")
            return True
        except subprocess.CalledProcessError as e:
            error_message = e.stderr or e.stdout
            logger.warning(f"Prometheus rules check failed for {chart_name}, skipping this chart")
            logger.warning(f"Error: {error_message}")
            self.chart_updates = [update for update in self.chart_updates if update['chart'] != chart_name]            
            self.create_github_issue(
                chart_name, 
                f"Prometheus rules check failed:\n\n```\n{error_message}\n```"
            )
            return False

    def _test_prometheus_rules(self, chart_path, chart_name):
        """Run tests for Prometheus rules using native promtool."""
        tests_dir = os.path.join(chart_path, "tests/prometheus")
        if not os.path.exists(tests_dir) or not os.listdir(tests_dir):
            logger.info(f"No Prometheus tests found for {chart_name}, skipping tests")
            return True
        logger.info(f"Testing Prometheus rules for {chart_name}")
        try:
            test_files = [
                os.path.join(tests_dir, f)
                for f in os.listdir(tests_dir)
                if os.path.isfile(os.path.join(tests_dir, f))
            ]
            if not test_files:
                return True
            result = subprocess.run(
                ['promtool', 'test', 'rules'] + test_files,
                check=True, capture_output=True, text=True
            )
            logger.info(f"Prometheus tests passed for {chart_name}")
            return True
        except subprocess.CalledProcessError as e:
            error_message = e.stderr or e.stdout
            logger.warning(f"Prometheus tests failed for {chart_name}, skipping this chart")
            logger.warning(f"Error: {error_message}")            
            self.chart_updates = [update for update in self.chart_updates if update['chart'] != chart_name]            
            self.create_github_issue(
                chart_name, 
                f"Prometheus rule tests failed:\n\n```\n{error_message}\n```"
            )
            return False

    def create_github_issue(self, chart_name, error_message):
        """Create or update a GitHub issue for a chart that failed linting."""
        if self.dry_run:
            logger.info(f"DRY RUN: Would create/update GitHub issue for failed chart {chart_name}")
            return
        github_token = os.getenv('GH_TOKEN') or os.getenv('GITHUB_TOKEN')
        if not github_token:
            logger.error("Neither GH_TOKEN nor GITHUB_TOKEN environment variables are set, cannot create issue")
            return
        try:
            remote_url = self.run_command(['git', 'config', '--get', 'remote.origin.url'])
            if remote_url:
                if remote_url.startswith('git@github.com:'):
                    remote_url = remote_url.replace('git@github.com:', '')
                elif remote_url.startswith('https://github.com/'):
                    remote_url = remote_url.replace('https://github.com/', '')
                if remote_url.endswith('.git'):
                    remote_url = remote_url[:-4]  
                owner, repo = remote_url.split('/')
            else:
                owner = "edixos"
                repo = "ekp-helm"                
            headers = {
                "Authorization": f"token {github_token}",
                "Accept": "application/vnd.github.v3+json"
            }
            search_params = {
                "q": f"repo:{owner}/{repo} is:issue is:open in:title Chart linting failed: {chart_name}"
            }
            search_response = requests.get(
                "https://api.github.com/search/issues",
                headers=headers,
                params=search_params
            )
            search_response.raise_for_status()
            existing_issues = search_response.json().get("items", [])                
            title = f"Chart linting failed: {chart_name}"            
            body = (
                f"## Chart Linting Failed\n\n"
                f"The Helm chart **{chart_name}** failed linting during the automated dependency update process.\n\n"
                f"### Error Details\n"
                f"```yaml\n"
                f"{error_message}\n"
                f"```\n\n"
                f"This issue was automatically created by the dependency update workflow.\n"
                f"Please investigate and fix the issue to ensure the chart can be properly updated in the future."
            )
            
            comment_body = (
                f"### ⚠️ New Failure Detected on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
                f"```yaml\n"
                f"{error_message}\n"
                f"```\n\n"
                f"The chart failed checking again in the latest automation run."
            )

            if existing_issues:
                issue = existing_issues[0]
                issue_number = issue["number"]
                issue_url = issue["html_url"]
                
                comment_url = f"https://api.github.com/repos/{owner}/{repo}/issues/{issue_number}/comments"
                requests.post(
                    comment_url,
                    headers=headers,
                    json={"body": comment_body}
                ).raise_for_status()
                logger.info(f"Updated existing issue #{issue_number}: {issue_url}")
            else:
                issue_url = f"https://api.github.com/repos/{owner}/{repo}/issues"
                response = requests.post(
                    issue_url,
                    headers=headers,
                    json={"title": title, "body": body}
                )
                response.raise_for_status()
                issue_data = response.json()
                logger.info(f"Created new issue #{issue_data['number']}: {issue_data['html_url']}")
        except Exception as e:
            logger.error(f"Failed to create/update GitHub issue: {str(e)}")
            return None

    def generate_pr_body(self):
        """Generate a detailed PR body with tables showing version changes."""
        if not self.chart_updates:
            return None
        chart_updates = {}
        for update in self.chart_updates:
            chart_name = update['chart']
            if chart_name not in chart_updates:
                chart_updates[chart_name] = []
            chart_updates[chart_name].append(update)
        try:
            remote_url = self.run_command(['git', 'config', '--get', 'remote.origin.url'])
            if remote_url:
                if remote_url.startswith('git@github.com:'):
                    remote_url = remote_url.replace('git@github.com:', 'https://github.com/')
                if remote_url.endswith('.git'):
                    remote_url = remote_url[:-4]
            else:
                remote_url = "https://github.com/edixos/ekp-helm"
        except Exception:
            remote_url = "https://github.com/edixos/ekp-helm"

        pr_body = "## Automated Helm Chart Dependency Updates\n\n"
        pr_body += "This PR was automatically generated to update Helm chart dependencies to their latest versions.\n\n"
        pr_body += "### Updated Charts\n\n"

        for chart_name, updates in chart_updates.items():
            pr_body += f"#### {chart_name}\n\n"
            pr_body += "| Dependency | Previous Version | New Version | Commit |\n"
            pr_body += "|------------|-----------------|------------|--------|\n"

            commit_hash = self.run_command(['git', 'log', '-n', '1', '--pretty=format:%H', '--', f'charts/{chart_name}'])            
            for update in updates:
                dep_name = update['dependency']
                from_ver = update['from_version']
                to_ver = update['to_version']
                if commit_hash:
                    commit_short = commit_hash[:7]
                    commit_url = f"{remote_url}/commit/{commit_hash}"
                    pr_body += f"| {dep_name} | {from_ver} | {to_ver} | [{commit_short}]({commit_url}) |\n"
                else:
                    pr_body += f"| {dep_name} | {from_ver} | {to_ver} | - |\n"
            pr_body += "\n"
        pr_body += self._values_report_markdown()
        pr_body += "Auto-generated by the [Auto Bump Helm Dependencies](.github/workflows/auto-bump-helm-deps.yml) workflow."
        return pr_body

    def _values_report_markdown(self):
        """PR body section listing the values.yaml decisions a reviewer should look at."""
        rows = [r for r in self.values_report if r['dropped'] or r.get('fallback')]
        kept = [r for r in self.values_report if r['kept']]
        if not rows and not kept:
            return ""
        md = "### values.yaml review\n\n"
        for r in rows:
            if r.get('fallback'):
                md += (f"- :warning: **{r['chart']}** (`{r['alias']}`): {r['fallback']}, so values were compared by "
                       f"whole top-level key. Check that upstream changes reached values.yaml.\n")
            for path in r['dropped']:
                md += (f"- :warning: **{r['chart']}**: upstream removed `{path}`, which this chart had overridden. "
                       f"Check whether the setting moved to a new key.\n")
        if kept:
            md += "\n<details><summary>Overrides kept</summary>\n\n"
            for r in kept:
                md += f"- **{r['chart']}**: " + ", ".join(f"`{p}`" for p in r['kept']) + "\n"
            md += "\n</details>\n"
        return md + "\n"

    # STEP 7: Process all charts in directory
    def process_all_charts(self):
        charts_dir = "./charts"
        if not os.path.exists(charts_dir):
            logger.error("Charts directory not found")
            return False
        
        # Phase 1: Pre-register all helm repos before fetching versions
        for chart_name in sorted(os.listdir(charts_dir)):
            if self.target_chart and chart_name != self.target_chart:
                continue
            chart_path = os.path.join(charts_dir, chart_name)
            chart_yaml_path = os.path.join(chart_path, 'Chart.yaml')
            if not os.path.isdir(chart_path) or not os.path.exists(chart_yaml_path):
                continue
            with open(chart_yaml_path) as f:
                chart_data = yaml.load(f)
            for dep in chart_data.get('dependencies', []):
                if not self.is_vendored(dep):
                    self.add_helm_repo(dep['repository'])

        # Phase 2: Single bulk repo update
        self.update_all_repos()

        # Phase 3: Prefetch latest versions in parallel
        self._prefetch_latest_versions(charts_dir)

        # Phase 4: Process each chart (uses cached versions)
        updates_found = False
        for chart_name in sorted(os.listdir(charts_dir)):
            if self.target_chart and chart_name != self.target_chart:
                continue
            chart_path = os.path.join(charts_dir, chart_name)
            if os.path.isdir(chart_path) and self.update_single_chart(chart_path):
                updates_found = True
        return updates_found
    
    # STEP 8: Handle Git operations
    def create_git_changes(self, updates_found):
        if not updates_found or self.dry_run:
            logger.info("Skipping git operations")
            return False
        
        self._setup_git_config()
        if not self._create_branch(): return False
        
        if self._commit_changes() and self._push_branch():
            logger.info(f"Successfully pushed branch {self.branch_name}")
            return True
        return False
    
    def _setup_git_config(self):
        self.run_command(['git', 'config', '--global', 'user.name', 'GitHub Actions'])
        self.run_command(['git', 'config', '--global', 'user.email', 'actions@github.com'])
    
    def _create_branch(self):
        current_branch = self.run_command(['git', 'branch', '--show-current'])
        if current_branch == "main":
            return self.run_command(['git', 'checkout', '-b', self.branch_name]) is not None        
        self.run_command(['git', 'add', '-A'])
        self.run_command(['git', 'stash'])        
        self.run_command(['git', 'checkout', 'main'])
        result = self.run_command(['git', 'checkout', '-b', self.branch_name]) is not None        
        self.run_command(['git', 'stash', 'pop'])
        return result
    
    def _commit_changes(self):
        if not self.chart_updates: return False
        chart_updates = {}
        for update in self.chart_updates:
            chart_name = update['chart']
            if chart_name not in chart_updates:
                chart_updates[chart_name] = []
            chart_updates[chart_name].append(update)
        charts_dir = "./charts"
        all_commits_succeeded = True        
        if os.path.exists('CHANGELOG.md'):
            os.remove('CHANGELOG.md')
        self.run_command(['git', 'rm', '-f', '--cached', 'CHANGELOG.md', '--ignore-unmatch'])
        if not os.path.exists('.gitignore'):
            open('.gitignore', 'a').close()
        with open('.gitignore', 'a') as f:
            f.write('CHANGELOG.md\n')
        if os.path.isdir('etc/'):
            self.run_command(['git', 'reset', '--', 'etc/'])
            self.run_command(['git', 'checkout', '--', 'etc/'])
        for chart_name, updates in chart_updates.items():
            chart_path = os.path.join(charts_dir, chart_name)
            for filename in ["Chart.yaml", "values.yaml", "README.md"]:
                filepath = os.path.join(chart_path, filename)
                if os.path.exists(filepath): self.run_command(['git', 'add', filepath])
            dep_dir = os.path.join(chart_path, "charts")
            if os.path.isdir(dep_dir): self.run_command(['git', 'add', dep_dir])
            lock_file = os.path.join(chart_path, "Chart.lock")
            if os.path.exists(lock_file): self.run_command(['git', 'add', lock_file])
            deps = [f"{u['dependency']} ({u['from_version']} → {u['to_version']})" for u in updates]
            commit_msg = f"chore(helm): update {chart_name} dependencies\n\nUpdates: {', '.join(deps)}"
            if self.run_command(['git', 'commit', '-m', commit_msg]) is None:
                all_commits_succeeded = False
        self.run_command(['git', 'checkout', '--', '.gitignore'])
        return all_commits_succeeded

    def _push_branch(self):
        return self.run_command(['git', 'push', '-u', 'origin', self.branch_name]) is not None

def main():
    dry_run = os.getenv('DRY_RUN', 'false').lower() == 'true'
    skip_pr = os.getenv('SKIP_PR', 'true').lower() == 'true'
    update_values = os.getenv('UPDATE_VALUES', 'true').lower() == 'true'
    target_chart = os.getenv('TARGET_CHART', '').strip() or None

    # CLI --chart flag overrides env var
    if '--chart' in sys.argv:
        idx = sys.argv.index('--chart')
        if idx + 1 < len(sys.argv):
            target_chart = sys.argv[idx + 1]

    updater = HelmChartUpdater(dry_run, skip_pr, update_values, target_chart)
    updates_found = updater.process_all_charts()
    
    if updates_found:
        updater.create_git_changes(updates_found)
        pr_body = updater.generate_pr_body()
    else:
        pr_body = None
    
    if 'GITHUB_OUTPUT' in os.environ:
        with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
            f.write(f"updated={str(updates_found).lower()}\n")
            if updates_found:
                f.write(f"commit_message=chore: update helm dependencies\n")
                f.write(f"branch={updater.branch_name}\n")
                if pr_body:
                    f.write(f"pr_body<<EOF\n{pr_body}\nEOF\n")

if __name__ == "__main__":
    main()