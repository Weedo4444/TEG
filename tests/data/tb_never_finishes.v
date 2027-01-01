// A testbench that forgets $finish: the clock runs forever.
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
endmodule
