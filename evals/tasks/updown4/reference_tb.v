// Reference testbench for updown4: compares the DUT with a behavioural model on every cycle.
`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg rst = 1;
  reg up = 0;
  wire [3:0] count;

  integer cyc = 0;
  reg ready = 0;
  reg [3:0] exp;

  updown4 dut(.clk(clk), .rst(rst), .up(up), .count(count));

  always #5 clk = ~clk;

  // The DUT output is compared just before each rising edge, so it reflects the previous edge
  // and the inputs driven since then. This also catches asynchronous behaviour.
  always @(posedge clk) begin
    if (ready && (count !== exp)) begin
      $display("TEST FAILED: cycle %0d", cyc);
      $finish;
    end
    ready <= 1;
    exp <= rst ? 4'd0 : (up ? exp + 4'd1 : exp - 4'd1);
  end

  always @(negedge clk) begin
    cyc = cyc + 1;
    rst = (cyc < 3) || ($urandom % 24 == 0);
    up = ($urandom % 4) != 0;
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
