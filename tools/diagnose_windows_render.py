#!/usr/bin/env python3
import pathlib, re, sys
root=pathlib.Path(sys.argv[1])
patterns=re.compile(r'outline|border|stroke|black|shadow|SDL_SetRenderDrawColor|SDL_RenderDraw|SDL_RenderCopy|draw_sprite|sprite|texture',re.I)
ext={'.c','.cc','.cpp','.h','.hpp'}
hits=[]
for p in root.rglob('*'):
    if p.suffix.lower() not in ext or any(x in p.parts for x in ('build','.git')):
        continue
    try: lines=p.read_text(encoding='utf-8',errors='ignore').splitlines()
    except Exception: continue
    for i,line in enumerate(lines):
        if patterns.search(line):
            lo=max(0,i-3); hi=min(len(lines),i+4)
            hits.append((str(p.relative_to(root)),i+1,'\n'.join(f'{j+1}: {lines[j]}' for j in range(lo,hi))))
print('=== AETHEL RENDERING DIAGNOSTIC ===')
print('Files scanned:',sum(1 for p in root.rglob('*') if p.suffix.lower() in ext))
for path,n,ctx in hits[:220]:
    print(f'\n--- {path}:{n} ---\n{ctx}')
print('\nTotal matching lines:',len(hits))
