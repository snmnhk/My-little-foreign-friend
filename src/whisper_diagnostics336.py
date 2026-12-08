"""Small read-only diagnostics; never alter decoding, CPU affinity, or transcript text."""
from pathlib import Path
import os,re

def engine_timings(stderr):
    data={}
    for line in (stderr or '').splitlines():
        match=re.search(r'\b(load|mel|sample|encode|decode|batchd|prompt|total) time\s*=\s*([0-9.]+) ms(?:\s*/\s*(\d+) runs)?',line)
        if match:
            name,ms,calls=match.groups();data[name+'_ms']=float(ms)
            if calls is not None:data[name+'_calls']=int(calls)
        match=re.search(r'fallbacks\s*=\s*(\d+) p\s*/\s*(\d+) h',line)
        if match:data.update(fallback_probability=int(match[1]),fallback_entropy=int(match[2]))
    return data

def system_snapshot():
    def read(path):
        try:return Path(path).read_text().strip()
        except (OSError,ValueError):return None
    try:
        load=list(os.getloadavg()) if hasattr(os,'getloadavg') else None
        thermal=Path('/sys/class/thermal');cpu=Path('/sys/devices/system/cpu')
        return dict(load=load,temperatures_millicelsius={p.name:read(p/'temp') for p in thermal.glob('thermal_zone*')},
            cpu_frequency_khz={p.name:read(p/'cpufreq/scaling_cur_freq') for p in cpu.glob('cpu[0-9]*') if p.name[3:].isdigit()})
    except (OSError,ValueError):return {}
