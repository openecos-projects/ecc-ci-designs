// MPW: three full core implementations plus one 20-pad ICS55-v2 top.
// Standalone merged RTL: complete core definitions and the IO top follow.
// This is one source file containing four modules, not hard-macro stubs.
`timescale 1ns/1ps
`default_nettype wire

// BEGIN mpc/core/case1/rtl/case1_counter.v
// Synthesizable, technology-independent RTL for backend flow testing.
// Ordinary logic ports only: no IO cell, standard-cell or memory-macro instances.
`timescale 1ns/1ps
`default_nettype none
module case1_counter (
    input wire clock,
    input wire reset,
    input wire [7:0] data_in,
    output wire [31:0] data_out
);
    wire [255:0] lane_state;
    genvar lane;
    generate
        for (lane = 0; lane < 8; lane = lane + 1) begin : g_counter
            localparam [31:0] STEP = lane + 1;
            reg [31:0] count;
            always @(posedge clock) begin
                if (reset)
                    count <= STEP;
                else
                    count <= count + {24'b0, data_in} + STEP;
            end
            assign lane_state[lane * 32 +: 32] = count;
        end
    endgenerate
    // All counters contribute to the observable result.
    assign data_out = lane_state[31:0] ^ lane_state[63:32]
                    ^ lane_state[95:64] ^ lane_state[127:96]
                    ^ lane_state[159:128] ^ lane_state[191:160]
                    ^ lane_state[223:192] ^ lane_state[255:224];
endmodule

`default_nettype wire
// END mpc/core/case1/rtl/case1_counter.v

// BEGIN mpc/core/case2/rtl/case2_alu.v
// Synthesizable, technology-independent RTL for backend flow testing.
// Ordinary logic ports only: no IO cell, standard-cell or memory-macro instances.
`timescale 1ns/1ps
`default_nettype none
module case2_alu (
    input wire clock,
    input wire reset,
    input wire [7:0] data_in,
    output wire [31:0] data_out
);
    wire [31:0] operand = {data_in, data_in ^ 8'h3c, ~data_in, data_in};
    wire [255:0] pipeline;
    genvar stage;
    generate
        for (stage = 0; stage < 8; stage = stage + 1) begin : g_stage
            localparam [31:0] BIAS = 32'h10203041 + stage;
            reg [31:0] value;
            wire [31:0] previous;
            if (stage == 0) begin : g_first
                assign previous = operand;
            end else begin : g_next
                assign previous = pipeline[(stage - 1) * 32 +: 32];
            end
            always @(posedge clock) begin
                if (reset)
                    value <= BIAS;
                else begin
                    case (data_in[1:0])
                        2'b00: value <= previous + operand + BIAS;
                        2'b01: value <= previous ^ {value[28:0], value[31:29]} ^ operand;
                        2'b10: value <= {previous[15:0], previous[31:16]} + operand;
                        2'b11: value <= previous - value + BIAS;
                    endcase
                end
            end
            assign pipeline[stage * 32 +: 32] = value;
        end
    endgenerate
    assign data_out = pipeline[31:0] ^ pipeline[63:32]
                    ^ pipeline[95:64] ^ pipeline[127:96]
                    ^ pipeline[159:128] ^ pipeline[191:160]
                    ^ pipeline[223:192] ^ pipeline[255:224];
endmodule

`default_nettype wire
// END mpc/core/case2/rtl/case2_alu.v

// BEGIN mpc/core/case3/rtl/case3_shift.v
// Synthesizable, technology-independent RTL for backend flow testing.
// Ordinary logic ports only: no IO cell, standard-cell or memory-macro instances.
`timescale 1ns/1ps
`default_nettype none
module case3_shift (
    input wire clock,
    input wire reset,
    input wire [7:0] data_in,
    output wire [31:0] data_out
);
    reg [31:0] feedback_state;
    wire feedback_bit = feedback_state[31] ^ feedback_state[21]
                      ^ feedback_state[1] ^ feedback_state[0] ^ data_in[0];
    wire [511:0] shift_state;
    always @(posedge clock) begin
        if (reset)
            feedback_state <= 32'h1;
        else
            feedback_state <= {feedback_state[30:0], feedback_bit} ^ {24'b0, data_in};
    end
    genvar stage;
    generate
        for (stage = 0; stage < 16; stage = stage + 1) begin : g_shift
            localparam [31:0] SEED = 32'h01010101 * (stage + 1);
            reg [31:0] value;
            wire [31:0] previous;
            if (stage == 0) begin : g_first
                assign previous = feedback_state;
            end else begin : g_next
                assign previous = shift_state[(stage - 1) * 32 +: 32];
            end
            always @(posedge clock) begin
                if (reset)
                    value <= SEED;
                else if (data_in[7])
                    value <= previous;
            end
            assign shift_state[stage * 32 +: 32] = value;
        end
    endgenerate
    assign data_out = feedback_state
                    ^ shift_state[31:0] ^ shift_state[63:32]
                    ^ shift_state[95:64] ^ shift_state[127:96]
                    ^ shift_state[159:128] ^ shift_state[191:160]
                    ^ shift_state[223:192] ^ shift_state[255:224]
                    ^ shift_state[287:256] ^ shift_state[319:288]
                    ^ shift_state[351:320] ^ shift_state[383:352]
                    ^ shift_state[415:384] ^ shift_state[447:416]
                    ^ shift_state[479:448] ^ shift_state[511:480];
endmodule

`default_nettype wire
// END mpc/core/case3/rtl/case3_shift.v

// BEGIN mpc/top/rtl/top.v (hard-macro preservation attributes removed)
// MPW top: all core implementations are present in this same file.
`timescale 1ns/1ps
`default_nettype none

module top (
    input wire clock,
    input wire reset,
    input wire [7:0] test_in,
    output wire [9:0] test_out
);
    wire core_clock;
    wire core_reset;
    wire [7:0] core_test_in;
    reg [9:0] core_test_out;
    wire [9:0] pad_test_out;
    wire [31:0] case1_data;
    wire [31:0] case2_data;
    wire [31:0] case3_data;
    wire [3:0] case1_observe;
    wire [2:0] case2_observe;
    wire [2:0] case3_observe;
    assign test_out = pad_test_out;

    (* keep = 1, dont_touch = "yes" *)
    PDISDU u_iocell_clock (
        .PAD(clock), .C(core_clock),
        .IE(1'b1), .ST(1'b0), .PU(1'b0), .PD(1'b0)
    );
    (* keep = 1, dont_touch = "yes" *)
    PDISDU u_iocell_reset (
        .PAD(reset), .C(core_reset),
        .IE(1'b1), .ST(1'b0), .PU(1'b0), .PD(1'b0)
    );
    genvar bit_index;
    generate
        for (bit_index = 0; bit_index < 8; bit_index = bit_index + 1) begin : g_iocell_test_in
            (* keep = 1, dont_touch = "yes" *)
            PDISDU u_iocell (
                .PAD(test_in[bit_index]), .C(core_test_in[bit_index]),
                .IE(1'b1), .ST(1'b0), .PU(1'b0), .PD(1'b0)
            );
        end
        for (bit_index = 0; bit_index < 10; bit_index = bit_index + 1) begin : g_iocell_test_out
            (* keep = 1, dont_touch = "yes" *)
            PDBSDU u_iocell (
                .PAD(pad_test_out[bit_index]), .A(core_test_out[bit_index]), .C(),
                .OE(1'b1), .IE(1'b0), .ST(1'b0),
                .PU(1'b0), .PD(1'b0), .S0(1'b0), .S1(1'b0), .S2(1'b0)
            );
        end
    endgenerate

    // Three independent cores share only clock, reset and external stimulus.
    case1_counter u_case1 (
        .clock(core_clock), .reset(core_reset), .data_in(core_test_in),
        .data_out(case1_data)
    );

    case2_alu u_case2 (
        .clock(core_clock), .reset(core_reset), .data_in(core_test_in),
        .data_out(case2_data)
    );

    case3_shift u_case3 (
        .clock(core_clock), .reset(core_reset), .data_in(core_test_in),
        .data_out(case3_data)
    );

    // Observe all 32 output bits of case1; no data path enters another core.
    assign case1_observe[0] = ^{case1_data[0], case1_data[4], case1_data[8], case1_data[12], case1_data[16], case1_data[20], case1_data[24], case1_data[28]};
    assign case1_observe[1] = ^{case1_data[1], case1_data[5], case1_data[9], case1_data[13], case1_data[17], case1_data[21], case1_data[25], case1_data[29]};
    assign case1_observe[2] = ^{case1_data[2], case1_data[6], case1_data[10], case1_data[14], case1_data[18], case1_data[22], case1_data[26], case1_data[30]};
    assign case1_observe[3] = ^{case1_data[3], case1_data[7], case1_data[11], case1_data[15], case1_data[19], case1_data[23], case1_data[27], case1_data[31]};

    // Observe all 32 output bits of case2; no data path enters another core.
    assign case2_observe[0] = ^{case2_data[0], case2_data[3], case2_data[6], case2_data[9], case2_data[12], case2_data[15], case2_data[18], case2_data[21], case2_data[24], case2_data[27], case2_data[30]};
    assign case2_observe[1] = ^{case2_data[1], case2_data[4], case2_data[7], case2_data[10], case2_data[13], case2_data[16], case2_data[19], case2_data[22], case2_data[25], case2_data[28], case2_data[31]};
    assign case2_observe[2] = ^{case2_data[2], case2_data[5], case2_data[8], case2_data[11], case2_data[14], case2_data[17], case2_data[20], case2_data[23], case2_data[26], case2_data[29]};

    // Observe all 32 output bits of case3; no data path enters another core.
    assign case3_observe[0] = ^{case3_data[0], case3_data[3], case3_data[6], case3_data[9], case3_data[12], case3_data[15], case3_data[18], case3_data[21], case3_data[24], case3_data[27], case3_data[30]};
    assign case3_observe[1] = ^{case3_data[1], case3_data[4], case3_data[7], case3_data[10], case3_data[13], case3_data[16], case3_data[19], case3_data[22], case3_data[25], case3_data[28], case3_data[31]};
    assign case3_observe[2] = ^{case3_data[2], case3_data[5], case3_data[8], case3_data[11], case3_data[14], case3_data[17], case3_data[20], case3_data[23], case3_data[26], case3_data[29]};

    // Output partition: case1 [3:0], case2 [6:4], case3 [9:7].
    always @(posedge core_clock) begin
        if (core_reset)
            core_test_out <= 10'b0;
        else
            core_test_out <= {case3_observe, case2_observe, case1_observe};
    end
endmodule

`default_nettype wire
// END mpc/top/rtl/top.v
