// Reference testbench for shift8: compares the DUT with a behavioural model on every cycle.
`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg rst = 1;
  reg en = 0;
  reg din = 0;
  wire [7:0] q;

  integer cyc = 0;
  reg ready = 0;
  reg [7:0] exp;

  shift8 dut(.clk(clk), .rst(rst), .en(en), .din(din), .q(q));

  always #5 clk = ~clk;

  // The DUT output is compared just before each rising edge, so it reflects the previous edge
  // and the inputs driven since then. This also catches asynchronous behaviour.
  always @(posedge clk) begin
    if (ready && (q !== exp)) begin
      $display("TEST FAILED: cycle %0d", cyc);
      $finish;
    end
    ready <= 1;
    exp <= rst ? 8'd0 : (en ? {exp[6:0], din} : exp);
  end

  always @(negedge clk) begin
    cyc = cyc + 1;
    rst = (cyc < 3) || ($urandom % 24 == 0);
    en = $urandom;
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
