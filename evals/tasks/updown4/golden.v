module updown4(input clk, input rst, input up, output reg [3:0] count);
  always @(posedge clk)
    if (rst)      count <= 4'd0;
    else if (up)  count <= count + 4'd1;
    else          count <= count - 4'd1;
endmodule
