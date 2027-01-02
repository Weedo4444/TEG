// Reference testbench for prio_enc: compares the DUT with a behavioural model.
`timescale 1ns/1ps
module tb;
  reg [3:0] req;
  wire [1:0] idx;
  wire valid;
  reg [1:0] exp_idx;
  reg exp_valid;

  integer i;
  prio_enc dut(.req(req), .idx(idx), .valid(valid));

  initial begin
    for (i = 0; i < 16; i = i + 1) begin
      req = i;
      exp_valid = (i != 0);
      exp_idx = req[3] ? 2'd3 : req[2] ? 2'd2 : req[1] ? 2'd1 : 2'd0;
      #1;
      if (idx !== exp_idx || valid !== exp_valid) begin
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
