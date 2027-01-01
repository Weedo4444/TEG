// Reference testbench for pwm4: compares the DUT with a behavioural model on every cycle.
`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg rst = 1;
  reg [3:0] duty = 0;
  wire pwm_out;

  integer cyc = 0;
  reg ready = 0;
  reg [3:0] mcnt;

  pwm4 dut(.clk(clk), .rst(rst), .duty(duty), .pwm_out(pwm_out));

  always #5 clk = ~clk;

  // The DUT output is compared just before each rising edge, so it reflects the previous edge
  // and the inputs driven since then. This also catches asynchronous behaviour.
  always @(posedge clk) begin
    if (ready && (pwm_out !== (mcnt < duty))) begin
      $display("TEST FAILED: cycle %0d", cyc);
      $finish;
    end
    ready <= 1;
    mcnt <= rst ? 4'd0 : mcnt + 4'd1;
  end

  always @(negedge clk) begin
    cyc = cyc + 1;
    rst = (cyc < 3) || ($urandom % 24 == 0);
    duty = $urandom;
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
