"""Native three-byte DEFA7 RAND generator."""
class RandomSource:
    # DEFA7 RAND: three-byte state; boot-consumption order is not yet matched.
    def __init__(self):self.seed=0;self.hi=0xa5;self.lo=0x5a
    def rand(self):
        c=((self.lo>>3)^self.lo)&1
        old=self.hi;self.hi=(self.hi>>1)|(c<<7)
        self.lo=(self.lo>>1)|((old&1)<<7)
        b=(self.seed*3+17)&255
        t=b+self.lo
        self.seed=((t&255)+self.hi+(t>>8))&255
        return self.seed
    def rmax(self,n):
        a=self.rand()
        while a>n:a>>=1
        return a+1
    def word(self):return (self.hi<<8)|self.lo

