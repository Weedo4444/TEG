// Reference testbench for rise_detect: compares the DUT with a behavioural model on every cycle.
`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg rst = 1;
  reg sig = 0;
  wire pulse;

  integer cyc = 0;
  reg ready = 0;
  reg exp;
  reg prev;

  rise_detect dut(.clk(clk), .rst(rst), .sig(sig), .pulse(pulse));

  always #5 clk = ~clk;

  // The DUT output is compared just before each rising edge, so it reflects the previous edge
  // and the inputs driven since then. This also catches asynchronous behaviour.
  always @(posedge clk) begin
    if (ready && (pulse !== exp)) begin
      $display("TEST FAILED: cycle %0d", cyc);
      $finish;
    end
    ready <= 1;
    exp <= rst ? 1'b0 : (sig & ~prev);
    prev <= rst ? 1'b0 : sig;
  end

  always @(negedge clk) begin
    cyc = cyc + 1;
    rst = (cyc < 3) || ($urandom % 24 == 0);
    sig = $urandom;
  end

  initial begin
    repeat (4000) @(negedge clk);
    $display("TEST PASSED");
    $finish;
  end

  initial begin
    #200000;
    $display("TEST FAILED: watchdog timeout");
    $finish;
  end
endmodule
