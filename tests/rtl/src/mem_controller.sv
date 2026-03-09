// Memory controller
module mem_controller #(
  parameter DATA_WIDTH = 64
) (
  input logic clk,
  input logic rst_n
);

  // Instantiate AXI interface
  axi_interface u_axi_if (
    .clk(clk),
    .rst_n(rst_n),
    .axi_awaddr(32'h0),
    .axi_wdata(DATA_WIDTH'(0))
  );

  // Instantiate SRAM interface
  sram_interface u_sram_if (
    .clk(clk),
    .sram_addr(20'h0),
    .sram_data(DATA_WIDTH'(0))
  );

endmodule
