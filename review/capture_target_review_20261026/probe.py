"""Reproduce a fixed source-suitability probe, without inference or tuning."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
from PIL import Image, ImageDraw, __version__ as pillow_version


def run(*args):
    return subprocess.check_output(args)


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def sheet(images, labels, path, columns=4):
    out = Image.new('RGB', (columns * 320, ((len(images)+columns-1)//columns)*202), 'white')
    draw = ImageDraw.Draw(out)
    for i, (im, label) in enumerate(zip(images, labels)):
        x, y = i % columns * 320, i // columns * 202
        out.paste(im.resize((320, 180)), (x, y))
        draw.text((x+3, y+182), label, fill='black')
    out.save(path, quality=90)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('source_dir', type=Path)
    p.add_argument('output_dir', type=Path)
    args = p.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    meta = {'code_basis': '85d49869cd818b778c37c0c1937ed95335fcc50f',
            'script_sha256': sha(Path(__file__)), 'pillow': pillow_version,
            'ffmpeg': run('ffmpeg','-version').decode().splitlines()[0], 'sources': []}
    overview, labels = [], []
    for i in range(3):
        path = args.source_dir / f'source_{i:04}.mkv'
        info = json.loads(run('ffprobe','-v','error','-show_entries',
                             'format=start_time,duration:stream=width,height,r_frame_rate',
                             '-of','json',str(path)))
        for t in [15,45,75,105]:
            data = run('ffmpeg','-v','error','-ss',str(t),'-i',str(path),'-frames:v','1',
                       '-f','image2pipe','-vcodec','png','-')
            overview.append(Image.open(io.BytesIO(data)).convert('RGB'))
            labels.append(f'{path.stem} +{t}s')
        hashes = run('ffmpeg','-v','error','-ss','45','-i',str(path),'-t','2',
                     '-map','0:v:0','-an','-f','framemd5','-').decode()
        (args.output_dir / f'{path.stem}-45-47.framemd5').write_text(hashes)
        rows = [r.split(',') for r in hashes.splitlines() if r and not r.startswith('#')]
        frames = run('ffmpeg','-v','error','-ss','45','-i',str(path),'-t','2',
                     '-vf','fps=10,scale=320:180','-an','-f','rawvideo','-pix_fmt','rgb24','-')
        stride = 320*180*3
        images = [Image.frombytes('RGB',(320,180),frames[j:j+stride]) for j in range(0,len(frames),stride)]
        sheet(images,[f'+{45+j/10:.1f}s' for j in range(len(images))],
              args.output_dir/f'{path.stem}-45-47.jpg')
        meta['sources'].append({'path': str(path), 'sha256': sha(path), 'bytes':path.stat().st_size,
                                'ffprobe':info,'native_frames_45_47':len(rows),
                                'unique_full_frame_hashes_45_47':len({r[-1].strip() for r in rows})})
    sheet(overview,labels,args.output_dir/'overview.jpg')
    meta['outputs'] = {p.name: {'sha256':sha(p),'bytes':p.stat().st_size}
                       for p in sorted(args.output_dir.iterdir()) if p.suffix in {'.jpg','.framemd5'}}
    (args.output_dir/'results.json').write_text(json.dumps(meta,indent=2)+'\n')


if __name__ == '__main__':
    main()
