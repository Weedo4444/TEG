module shift8(input clk, input rst, input en, input din, output reg [7:0] q);
  always @(posedge clk)
    if (rst)     q <= 8'd0;
    else if (en) q <= {q[6:0], din};
endmodule
