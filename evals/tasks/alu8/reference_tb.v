// Reference testbench for alu8: compares the DUT with a behavioural model.
`timescale 1ns/1ps
module tb;
  reg [7:0] a, b;
  reg [1:0] op;
  wire [7:0] y;
  reg [7:0] exp;

  integer i;
  alu8 dut(.a(a), .b(b), .op(op), .y(y));

  initial begin
    for (i = 0; i < 4000; i = i + 1) begin
      a = $urandom;
      b = $urandom;
      op = $urandom;
      case (op)
        2'd0: exp = a + b;
        2'd1: exp = a - b;
        2'd2: exp = a & b;
        default: exp = a | b;
      endcase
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
