// DMA channel module (non-ANSI style for testing)
module dma_channel (
  clk,
  rst_n,
  req,
  ack,
  addr,
  data
);

  input clk;
  input rst_n;
  input req;
  output ack;
  output [31:0] addr;
  output [63:0] data;

  logic xfer_pending;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      xfer_pending <= 1'b0;
      ack <= 1'b0;
    end else begin
      ack <= req;
      xfer_pending <= req & !ack;
    end
  end

  assign addr = 32'h0;
  assign data = 64'h0;

endmodule
