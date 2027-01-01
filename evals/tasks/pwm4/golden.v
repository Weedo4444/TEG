module pwm4(input clk, input rst, input [3:0] duty, output pwm_out);
  reg [3:0] cnt;
  always @(posedge clk)
    if (rst) cnt <= 4'd0;
    else     cnt <= cnt + 4'd1;
  assign pwm_out = (cnt < duty);
endmodule
