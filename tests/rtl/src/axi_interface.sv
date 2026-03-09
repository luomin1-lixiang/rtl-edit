// AXI interface
module axi_interface (
  input logic clk,
  input logic rst_n,
  input logic [31:0] axi_awaddr,
  input logic [63:0] axi_wdata
);

  logic [31:0] addr_reg;
  logic [63:0] data_reg;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      addr_reg <= 32'h0;
      data_reg <= 64'h0;
    end else begin
      addr_reg <= axi_awaddr;
      data_reg <= axi_wdata;
    end
  end

endmodule
