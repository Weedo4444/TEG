module seq101(input clk, input rst, input din, output reg found);
  reg [1:0] hist;
  always @(posedge clk)
    if (rst) begin
      hist  <= 2'b00;
      found <= 1'b0;
    end else begin
      hist  <= {hist[0], din};
      found <= ({hist, din} == 3'b101);
    end
endmodule
