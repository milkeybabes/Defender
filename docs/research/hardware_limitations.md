# Original hardware limitations and deliberately omitted behavior

The goal is a native Python translation of Defender's gameplay, not a CPU emulator. We preserve visible destructive plotting, star relocation, original enemy movement, BCD score/replay rollover, and meaningful scoring exploits.

The original `DEFA7.SRC` executive overload routine `EXEC00`–`EXEC03` accumulates missed update pressure, reduces the star count from 16 to 3, and under continued overload relocates an eligible object into the inactive list. That object is not killed. The original IRQ and executive scheduling are separate, and severe workload may affect their relative progress.

A reported ten-humanoid carrying/depositing glitch can cause slow or unusual falling behavior or a freeze on original hardware. Multiple simultaneous carried humans are supported in the native implementation, but no deliberate processor-exhaustion slowdown or machine lockup is added. The exact cause of the reported glitch has not been established with a reproduction trace; overload and scheduler timing are a plausible explanation, not a proven diagnosis. This is a deliberate scope decision rather than an accidental omission of a known scoring mechanism. A future source/trace comparison could refine overload behavior without making the native game lock up.
