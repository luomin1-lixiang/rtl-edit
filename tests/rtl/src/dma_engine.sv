// DMA engine with channel aggregation
module dma_engine (
  input logic clk,
  input logic rst_n
);

  // Instantiate DMA channels
  dma_channel u_dma_ch0 (
    .clk(clk),
    .rst_n(rst_n),
    .req(1'b0),
    .ack(),
    .addr(32'h0),
    .data(64'h0)
  );

  dma_channel u_dma_ch1 (
    .clk(clk),
    .rst_n(rst_n),
    .req(1'b0),
    .ack(),
    .addr(32'h0),
    .data(64'h0)
  );

  // Arbiter
  dma_arbiter u_arb (
    .clk(clk),
    .clk_fast(clk),
    .rst_n(rst_n)
  );

endmodule
