#!/usr/bin/env python3
"""把深度姿势图片镜像到资源站（配合 POSEWEAR_ASSET_HOST 分离部署）。

设了 POSEWEAR_ASSET_HOST 时，build.py 会把 depths.json 里的
https://ai-pose-depth-gallery.pages.dev/{thumbs,img}/ 改写成 <资源站>/d/{thumbs,img}/。
本脚本按同样规则下载这些图片：先存进缓存目录（重跑只补缺），再复制到 dist-assets/d/。

用法：python3 scripts/mirror-depth.py <缓存目录> <dist-assets 目录>
"""
import concurrent.futures as cf
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import depthpack  # noqa: E402

UPSTREAM = 'https://ai-pose-depth-gallery.pages.dev/'
UA = 'Mozilla/5.0 (PoseWear build)'


def urls(node):
    if isinstance(node, str):
        if node.startswith(UPSTREAM + 'thumbs/') or node.startswith(UPSTREAM + 'img/'):
            yield node
    elif isinstance(node, dict):
        for v in node.values():
            yield from urls(v)
    elif isinstance(node, list):
        for v in node:
            yield from urls(v)


def fetch(url, cache_dir):
    rel = url[len(UPSTREAM):]
    path = os.path.join(cache_dir, rel)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return rel, True
    os.makedirs(os.path.dirname(path), exist_ok=True)
    r = subprocess.run(['curl', '-sS', '-f', '-L', '--retry', '4', '--retry-delay', '3',
                        '-A', UA, '--max-time', '120', '-o', path + '.part', url])
    if r.returncode == 0 and os.path.getsize(path + '.part') > 0:
        os.replace(path + '.part', path)
        return rel, True
    return rel, False


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    cache_dir, assets_dir = sys.argv[1], sys.argv[2]
    todo = sorted(set(urls(depthpack.catalog()['payload'])))
    print(f'depth images: {len(todo)}')
    failed = []
    with cf.ThreadPoolExecutor(4) as ex:
        for rel, ok in ex.map(lambda u: fetch(u, cache_dir), todo):
            if not ok:
                failed.append(rel)
                continue
            dest = os.path.join(assets_dir, 'd', rel)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copyfile(os.path.join(cache_dir, rel), dest)
    if failed:
        print(f'failed: {len(failed)}', *failed[:20], sep='\n  ')
        sys.exit(1)


if __name__ == '__main__':
    main()
