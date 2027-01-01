module tick4(input clk, input rst, output tick);
  reg [1:0] cnt;
  always @(posedge clk)
    if (rst) cnt <= 2'd0;
    else     cnt <= cnt + 2'd1;
  assign tick = (cnt == 2'd3);
endmodule
