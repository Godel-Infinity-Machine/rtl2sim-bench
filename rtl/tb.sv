// Trace generator for lowRISC Ibex. Sample combinational outputs before the edge.
module tb;
  logic clk, rst_n, clear, valid, fault, ready;
  logic [31:0] addr, data;
  wire [1:0] busy;
  wire out_valid, err, plus2;
  wire [31:0] pc, insn;
  ibex_fetch_fifo #(.NUM_REQS(2), .ResetAll(1'b1)) dut (
    .clk_i(clk), .rst_ni(rst_n), .clear_i(clear), .busy_o(busy),
    .in_valid_i(valid), .in_addr_i(addr), .in_rdata_i(data), .in_err_i(fault),
    .cheriot_force_uc_i(1'b0), .out_ready_i(ready), .out_valid_o(out_valid),
    .out_addr_o(pc), .out_rdata_o(insn), .out_err_o(err), .out_err_plus2_o(plus2)
  );

  integer fd, n;
  string source;
  // Stage file reads separately. Verilator 5.020 can miss a combinational
  // update when $fscanf writes directly to an input of the DUT.
  logic new_case, offer, next_clear, next_fault, next_ready;
  logic [31:0] next_addr, next_data;
  logic [31:0] payload;
  initial begin
    if (!$value$plusargs("file=%s", source)) $fatal(1, "missing +file");
    fd = $fopen(source, "r");
    if (fd == 0) $fatal(1, "cannot open stimuli");
    clk = 0; rst_n = 0; valid = 0;
    while (!$feof(fd)) begin
      n = $fscanf(fd, "%b %b %h %b %h %b %b\n",
                  new_case, next_clear, next_addr, offer, next_data, next_fault, next_ready);
      if (n == 7) begin
        if (new_case) begin
          rst_n = 0; valid = 0; #1; clk = 1; #1; clk = 0; #1; rst_n = 1;
        end
        clear = next_clear;
        addr = next_addr;
        data = next_data;
        fault = next_fault;
        ready = next_ready;
        // A full FIFO cannot accept a new word even when popping, except on clear.
        valid = offer && (!busy[1] || clear);
        #1;
        if (valid && busy[1] && !clear) $fatal(1, "push to full FIFO");
        if (valid && busy[1] && dut.pop_fifo && !clear) $fatal(1, "push/pop on full");
        if ((^({busy, out_valid, pc})) === 1'bx) $fatal(1, "unknown control");
        // Ignore unspecified payload bits on compressed, invalid and faulted outputs.
        payload = (!out_valid || err) ? 32'd0 :
                  (insn[1:0] == 2'b11 ? insn : {16'd0, insn[15:0]});
        $display("ROW %b %08h %d %b %08h %b %b", valid, pc, busy, out_valid,
                 payload, out_valid && err, out_valid && err && plus2);
        clk = 1; #1; clk = 0; #1;
      end else if (!$feof(fd)) $fatal(1, "bad stimulus");
    end
    $fclose(fd);
    $finish;
  end
endmodule
