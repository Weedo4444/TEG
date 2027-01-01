// Reference testbench for seq101: compares the DUT with a behavioural model on every cycle.
`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg rst = 1;
  reg din = 0;
  wire found;

  integer cyc = 0;
  reg ready = 0;
  reg [2:0] mh;
  reg exp;

  seq101 dut(.clk(clk), .rst(rst), .din(din), .found(found));

  always #5 clk = ~clk;

  // The DUT output is compared just before each rising edge, so it reflects the previous edge
  // and the inputs driven since then. This also catches asynchronous behaviour.
  always @(posedge clk) begin
    if (ready && (found !== exp)) begin
      $display("TEST FAILED: cycle %0d", cyc);
      $finish;
    end
    ready <= 1;
    mh <= rst ? 3'd0 : {mh[1:0], din};
    exp <= rst ? 1'b0 : ({mh[1:0], din} == 3'b101);
  end

  always @(negedge clk) begin
    cyc = cyc + 1;
    rst = (cyc < 3) || ($urandom % 24 == 0);
    din = $urandom;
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
