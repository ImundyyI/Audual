module test #(
    parameter WIDTH = 8;
) (
    input   wire    clk,
    input   wire    reset,
    input   wire[WIDTH-1:0] din,
    output  reg[WIDTH-1:0] dout
);
    always @(posedge clk or negedge reset) begin
        if (reset) begin
            q <= 
        end else begin
        end
    end
    
endmodule