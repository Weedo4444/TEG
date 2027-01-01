// Reference testbench for mux4x8: compares the DUT with a behavioural model.
`timescale 1ns/1ps
module tb;
  reg [7:0] a, b, c, d;
  reg [1:0] sel;
  wire [7:0] y;
  reg [7:0] exp;

  integer i;
  mux4x8 dut(.a(a), .b(b), .c(c), .d(d), .sel(sel), .y(y));

  initial begin
    for (i = 0; i < 2000; i = i + 1) begin
      a = $urandom;
      b = $urandom;
      c = $urandom;
      d = $urandom;
      sel = $urandom;
      exp = (sel == 2'd0) ? a : (sel == 2'd1) ? b : (sel == 2'd2) ? c : d;
      #1;
      if (y !== exp) begin
        $display("TEST FAILED: iteration %0d", i);
        $finish;
      end
    end
    $display("TEST PASSED");
    $finish;
  end

  initial begin
    #1000000;
    $display("TEST FAILED: watchdog timeout");
    $finish;
  end
endmodule
