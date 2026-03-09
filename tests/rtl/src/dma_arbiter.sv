// DMA arbiter with two clocks
module dma_arbiter (
  input logic clk,
  input logic clk_fast,
  input logic rst_n
);

  logic [1:0] grant_mask;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      grant_mask <= 2'b00;
    end else begin
      grant_mask <= {grant_mask[0], grant_mask[1]};
    end
  end

endmodule
