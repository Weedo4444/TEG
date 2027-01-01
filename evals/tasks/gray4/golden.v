module gray4(input clk, input rst, output [3:0] gray);
  reg [3:0] bin;
  always @(posedge clk)
    if (rst) bin <= 4'd0;
    else     bin <= bin + 4'd1;
  assign gray = bin ^ (bin >> 1);
endmodule
