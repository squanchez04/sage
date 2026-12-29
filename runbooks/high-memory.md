# Pod killed for using too much memory
Symptoms: pods restart with OOMKilled and memory climbs steadily.
Fix: roll back the last deploy. If there was none, raise the memory limit by 25%.