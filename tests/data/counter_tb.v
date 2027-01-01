// Self-checking testbench: prints TEST PASSED or TEST FAILED and always calls $finish.
`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg rst = 1;
  wire [3:0] q;
  integer i;

  counter dut(.clk(clk), .rst(rst), .q(q));

  always #5 clk = ~clk;

  initial begin
    repeat (2) @(posedge clk);
    #1;
    if (q !== 4'd0) begin
      $display("TEST FAILED: q=%0d after reset, expected 0", q);
      $finish;
    end
    rst = 0;
    for (i = 1; i <= 20; i = i + 1) begin
      @(posedge clk);
      #1;
      if (q !== (i % 16)) begin
        $display("TEST FAILED: cycle %0d expected %0d got %0d", i, i % 16, q);
        $finish;
      end
    end
    $display("TEST PASSED");
    $finish;
  end
endmodule
