"""Local upload-to-report orchestration; no network services."""
import json, subprocess
from pathlib import Path
from video_processor import process_video
from movement import analyze
from assessment import assess
from presentation import readable_report

def browser_video(source,target):
    import imageio_ffmpeg
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-y','-i',str(source),'-an','-c:v','libx264','-pix_fmt','yuv420p','-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2','-movflags','+faststart',str(target)],check=True,capture_output=True,timeout=180)

def run(source,root,lift='unknown',progress=lambda p,t:None,tracker_factory=None):
    root=Path(root); progress(5,'Tracking body landmarks')
    kwargs={} if tracker_factory is None else {'tracker_factory':tracker_factory}
    pose=process_video(source,root/'pose',progress=lambda n:progress(min(39,5+n/3600*34),f'Tracking frame {n}'),**kwargs)
    progress(40,'Detecting repetitions, plate path and recording quality')
    movement=analyze(pose,source,root/'movement',root/'pose'/'annotated.mp4')
    progress(80,'Applying skill and validating findings')
    # Use the same validated JSON boundary as the standalone CLI.
    # NumPy scalar types from movement analysis are not native Python numbers.
    movement=json.loads((root/'movement'/'movement.json').read_text(encoding='utf8'))
    report=assess(movement,lift)
    progress(90,'Preparing browser video and report')
    warning=None
    try:
        browser_video(root/'movement'/'movement_annotated.mp4',root/'playable.mp4')
        video=(root/'playable.mp4').read_bytes()
    except (OSError, subprocess.SubprocessError, ImportError, RuntimeError):
        video=None; warning='Browser conversion failed. Download the original annotated MP4 to play locally.'
    result=dict(movement=movement,report=report,markdown=readable_report(report,movement),video=video,raw_video=(root/'movement'/'movement_annotated.mp4').read_bytes(),warning=warning)
    progress(100,'Analysis complete'); return result
