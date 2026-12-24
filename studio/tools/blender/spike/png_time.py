"""Throwaway (#24): seconds a frame of a beauty take's .blend by PNG compression, the settings taking turns in one run."""
import bpy, glob, os, shutil, sys, time
a = sys.argv[sys.argv.index('--') + 1:]; blend, n = a[a.index('--blend') + 1], int(a[a.index('--frames') + 1])
bpy.ops.wm.open_mainfile(filepath=blend); sc = bpy.context.scene; s = sc.render.image_settings
out = os.path.join(os.path.dirname(blend), 'png-time'); print('PNG mode', s.color_mode, s.color_depth, 'default', s.compression, flush=True)
sc.frame_start, sc.frame_end = 1, n
for turn in range(3):
    for c in (15, 0, 15, 0, 50) if turn == 0 else (15, 0):
        s.compression = c; shutil.rmtree(out, True); sc.render.filepath = os.path.join(out, 'f'); t = time.time()
        bpy.ops.render.render(animation=True); t = time.time() - t
        print('PNG %d: %.3f s a frame, %.2f MB a frame' % (c, t / n, sum(os.path.getsize(p) for p in glob.glob(out + '/*')) / n / 1e6), flush=True)
shutil.rmtree(out, True)
